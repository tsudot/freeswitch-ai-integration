"""
FreeSWITCH ESL AI Bridge - full STT->LLM->TTS loop
"""
import asyncio
import logging
import os
import shutil
from dotenv import load_dotenv
from ESL import ESLconnection
from stt import transcribe
from llm import get_response
from tts import synthesize

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s - %(message)s")
logger = logging.getLogger("bridge")

AUDIO_DIR = "/tmp/fs-ai"
os.makedirs(AUDIO_DIR, exist_ok=True)

class FreeSwitchESL:
    def __init__(self):
        self._conn = None

    def connect(self):
        self._conn = ESLconnection(
            os.getenv("FS_ESL_HOST", "127.0.0.1"),
            os.getenv("FS_ESL_PORT", "8021"),
            os.getenv("FS_ESL_PASSWORD", "ClueCon")
        )
        if not self._conn.connected():
            raise ConnectionError("ESL connection failed")
        self._conn.events("plain", "ALL")

    def execute(self, uuid, app, arg=""):
        return self._conn.executeAsync(uuid, app, arg)

    def next_event(self):
        return self._conn.recvEvent()


async def run_call(uuid: str, esl: FreeSwitchESL):
    session_dir = f"{AUDIO_DIR}/{uuid}"
    os.makedirs(session_dir, exist_ok=True)
    history = []
    turn = 0

    esl.execute(uuid, "answer", "")
    await asyncio.sleep(0.5)

    # greet
    greeting_path = f"{session_dir}/greeting.wav"
    if await synthesize("Buongiorno! Come posso aiutarti?", greeting_path):
        esl.execute(uuid, "playback", greeting_path)
        await asyncio.sleep(3)

    while turn < 15:
        turn += 1
        rec_path = f"{session_dir}/turn_{turn:02d}.wav"

        esl.execute(uuid, "record", f"{rec_path} 15 3")
        await asyncio.sleep(0.1)

        if not os.path.exists(rec_path) or os.path.getsize(rec_path) < 1000:
            logger.warning(f"[{uuid}] empty recording turn {turn}")
            break

        transcript, conf = await transcribe(rec_path)
        logger.info(f"[{uuid}] STT conf={conf:.2f}: {transcript!r}")

        if not transcript or conf < 0.5:
            retry_path = f"{session_dir}/retry_{turn}.wav"
            await synthesize("Scusa, non ho capito. Puoi ripetere?", retry_path)
            esl.execute(uuid, "playback", retry_path)
            await asyncio.sleep(2)
            continue

        if any(w in transcript.lower() for w in ["arrivederci", "ciao", "grazie mille"]):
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

    esl.execute(uuid, "hangup", "NORMAL_CLEARING")
    shutil.rmtree(session_dir, ignore_errors=True)
    logger.info(f"[{uuid}] call ended after {turn} turns")


async def main():
    esl = FreeSwitchESL()
    esl.connect()
    logger.info("bridge ready, waiting for calls")
    active = {}

    while True:
        event = esl.next_event()
        if not event:
            await asyncio.sleep(0.05)
            continue

        name = event.getHeader("Event-Name")
        uuid = event.getHeader("Unique-ID")

        if name == "CHANNEL_ANSWER" and uuid:
            logger.info(f"inbound call: {uuid}")
            active[uuid] = asyncio.create_task(run_call(uuid, esl))
        elif name == "CHANNEL_HANGUP" and uuid in active:
            active[uuid].cancel()
            del active[uuid]

        done = [u for u, t in active.items() if t.done()]
        for u in done:
            del active[u]

if __name__ == "__main__":
    asyncio.run(main())
