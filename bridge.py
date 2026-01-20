"""
FreeSWITCH ESL ↔ AI Bridge
Connects inbound SIP calls to an LLM-powered voice agent via FreeSWITCH Event Socket.
"""

import asyncio
import logging
import os
import shutil
import time
from dataclasses import dataclass
from typing import Optional

import aiohttp
from dotenv import load_dotenv
from ESL import ESLconnection
from stt import transcribe
from llm import get_response
from tts import synthesize

load_dotenv()
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s"
)
logger = logging.getLogger("bridge")

AUDIO_DIR = "/tmp/fs-ai"
os.makedirs(AUDIO_DIR, exist_ok=True)


@dataclass
class BridgeConfig:
    esl_host: str = os.getenv("FS_ESL_HOST", "127.0.0.1")
    esl_port: str = os.getenv("FS_ESL_PORT", "8021")
    esl_password: str = os.getenv("FS_ESL_PASSWORD", "ClueCon")
    max_turns: int = 20
    stt_confidence_threshold: float = 0.5
    max_record_seconds: int = 15
    silence_seconds: int = 3  # 3s works well - 5s was too slow

config = BridgeConfig()


class FreeSwitchESL:
    def __init__(self):
        self._conn = None

    def connect(self):
        self._conn = ESLconnection(config.esl_host, config.esl_port, config.esl_password)
        if not self._conn.connected():
            raise ConnectionError(f"ESL connection failed: {config.esl_host}:{config.esl_port}")
        self._conn.events("plain", "ALL")
        logger.info(f"ESL connected to {config.esl_host}:{config.esl_port}")

    def execute(self, uuid, app, arg=""):
        return self._conn.executeAsync(uuid, app, arg)

    def api(self, command):
        result = self._conn.api(command)
        return result.getBody() if result else ""

    def next_event(self):
        return self._conn.recvEvent()


async def run_call(uuid: str, esl: FreeSwitchESL):
    session_dir = f"{AUDIO_DIR}/{uuid}"
    os.makedirs(session_dir, exist_ok=True)
    history = []
    turn = 0
    start_time = time.time()

    try:
        esl.execute(uuid, "answer", "")
        await asyncio.sleep(0.5)

        greeting_path = f"{session_dir}/greeting.wav"
        if await synthesize("Buongiorno! Come posso aiutarti?", greeting_path):
            esl.execute(uuid, "playback", greeting_path)
            await asyncio.sleep(3)

        while turn < config.max_turns:
            turn += 1
            rec_path = f"{session_dir}/turn_{turn:02d}.wav"

            esl.execute(uuid, "record", f"{rec_path} {config.max_record_seconds} {config.silence_seconds}")
            await asyncio.sleep(0.1)

            if not os.path.exists(rec_path) or os.path.getsize(rec_path) < 1000:
                logger.warning(f"[{uuid}] empty recording turn {turn}")
                break

            transcript, conf = await transcribe(rec_path)
            logger.info(f"[{uuid}] STT conf={conf:.2f}: {transcript!r}")

            if not transcript or conf < config.stt_confidence_threshold:
                retry_path = f"{session_dir}/retry_{turn}.wav"
                await synthesize("Scusa, non ho capito. Puoi ripetere?", retry_path)
                esl.execute(uuid, "playback", retry_path)
                await asyncio.sleep(2)
                continue

            if any(w in transcript.lower() for w in ["arrivederci", "ciao", "grazie mille", "goodbye"]):
                bye_path = f"{session_dir}/bye.wav"
                await synthesize("Grazie per aver chiamato. Arrivederci!", bye_path)
                esl.execute(uuid, "playback", bye_path)
                await asyncio.sleep(3)
                break

            reply = await get_response(history, transcript)
            logger.info(f"[{uuid}] LLM: {reply!r}")

            reply_path = f"{session_dir}/reply_{turn:02d}.wav"
            if await synthesize(reply, reply_path):
                esl.execute(uuid, "playback", reply_path)
                await asyncio.sleep(max(1.5, len(reply.split()) * 0.4))

    except asyncio.CancelledError:
        logger.info(f"[{uuid}] call cancelled")
    except Exception as e:
        logger.error(f"[{uuid}] unexpected error: {e}", exc_info=True)
    finally:
        esl.execute(uuid, "hangup", "NORMAL_CLEARING")
        shutil.rmtree(session_dir, ignore_errors=True)
        duration = round(time.time() - start_time, 1)
        logger.info(f"[{uuid}] session complete — turns={turn} duration={duration}s")


async def main():
    esl = FreeSwitchESL()
    esl.connect()
    logger.info("Bridge ready, listening for inbound calls")
    active: dict[str, asyncio.Task] = {}

    while True:
        event = esl.next_event()
        if not event:
            await asyncio.sleep(0.05)
            continue

        name = event.getHeader("Event-Name")
        uuid = event.getHeader("Unique-ID")

        if name == "CHANNEL_ANSWER" and uuid:
            logger.info(f"Inbound call: {uuid}")
            active[uuid] = asyncio.create_task(run_call(uuid, esl))
        elif name == "CHANNEL_HANGUP" and uuid in active:
            active[uuid].cancel()
            del active[uuid]
            logger.info(f"Call ended: {uuid}")

        done = [u for u, t in active.items() if t.done()]
        for u in done:
            del active[u]

if __name__ == "__main__":
    asyncio.run(main())
