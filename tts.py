"""
OpenAI TTS with resampling.
OpenAI returns 24kHz audio. FreeSWITCH expects 8kHz for G.711.
Using sox to resample.
"""
import asyncio
import aiohttp
import os
import logging

logger = logging.getLogger("tts")

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

async def synthesize(text: str, output_path: str, voice: str = "nova") -> bool:
    payload = {
        "model": "tts-1",
        "input": text,
        "voice": voice,
        "response_format": "wav",
    }

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                "https://api.openai.com/v1/audio/speech",
                headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
                json=payload
            ) as resp:
                resp.raise_for_status()
                raw_bytes = await resp.read()

        # save raw 24kHz file
        raw_path = output_path.replace(".wav", "_24k.wav")
        with open(raw_path, "wb") as f:
            f.write(raw_bytes)

        # resample to 8kHz mono for FreeSWITCH
        proc = await asyncio.create_subprocess_exec(
            "sox", raw_path, "-r", "8000", "-c", "1", output_path,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        _, stderr = await proc.communicate()
        os.remove(raw_path)

        if proc.returncode != 0:
            logger.error(f"sox failed: {stderr.decode()}")
            return False
        return True

    except Exception as e:
        logger.error(f"TTS error: {e}")
        return False


async def get_duration_seconds(filepath: str) -> float:
    """Get audio duration using sox soxi."""
    try:
        proc = await asyncio.create_subprocess_exec(
            "soxi", "-D", filepath,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, _ = await proc.communicate()
        return float(stdout.decode().strip())
    except Exception:
        # fallback: estimate from word count
        return 2.0
