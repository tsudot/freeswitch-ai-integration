"""
Async FreeSWITCH ESL bridge.
Switched to asyncio so we can await STT/LLM/TTS without blocking the event loop.
"""
import asyncio
import logging
import os
from ESL import ESLconnection

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("bridge")

class FreeSwitchESL:
    def __init__(self):
        self._conn = None

    def connect(self):
        self._conn = ESLconnection("127.0.0.1", "8021", "ClueCon")
        if not self._conn.connected():
            raise ConnectionError("ESL connection failed")
        self._conn.events("plain", "ALL")
        logger.info("ESL connected")

    def execute(self, uuid, app, arg=""):
        return self._conn.executeAsync(uuid, app, arg)

    def next_event(self):
        return self._conn.recvEvent()


async def handle_call(uuid: str, esl: FreeSwitchESL):
    logger.info(f"handling call {uuid}")
    esl.execute(uuid, "answer", "")
    await asyncio.sleep(0.5)
    # TODO: add STT/LLM/TTS here
    esl.execute(uuid, "hangup", "NORMAL_CLEARING")


async def main():
    esl = FreeSwitchESL()
    esl.connect()
    active = {}

    while True:
        event = esl.next_event()
        if not event:
            await asyncio.sleep(0.05)
            continue

        name = event.getHeader("Event-Name")
        uuid = event.getHeader("Unique-ID")

        if name == "CHANNEL_ANSWER" and uuid:
            task = asyncio.create_task(handle_call(uuid, esl))
            active[uuid] = task
        elif name == "CHANNEL_HANGUP" and uuid in active:
            active[uuid].cancel()
            del active[uuid]

if __name__ == "__main__":
    asyncio.run(main())
