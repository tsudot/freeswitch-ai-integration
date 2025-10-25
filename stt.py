"""
Deepgram STT via REST API.
Using nova-2-phonecall model - specifically trained on 8kHz telephony audio.
"""
import aiohttp
import os
import logging

logger = logging.getLogger("stt")

DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY", "")

async def transcribe(filepath: str, language: str = "it") -> tuple[str, float]:
    url = "https://api.deepgram.com/v1/listen"
    params = {
        "model": "nova-2-phonecall",
        "language": language,
        "punctuate": "true",
    }
    headers = {
        "Authorization": f"Token {DEEPGRAM_API_KEY}",
        "Content-Type": "audio/wav",
    }

    with open(filepath, "rb") as f:
        data = f.read()

    async with aiohttp.ClientSession() as session:
        async with session.post(url, params=params, headers=headers, data=data) as resp:
            resp.raise_for_status()
            result = await resp.json()

    try:
        alt = result["results"]["channels"][0]["alternatives"][0]
        return alt["transcript"], alt["confidence"]
    except (KeyError, IndexError):
        return "", 0.0
