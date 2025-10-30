"""
OpenAI LLM call for voice responses.
Keeping max_tokens low - these are phone responses, not essays.
"""
import aiohttp
import asyncio
import os
import logging

logger = logging.getLogger("llm")

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
SYSTEM_PROMPT = """You are a professional AI receptionist for a business in Italy.
Keep responses SHORT - 1-2 sentences max. This is a phone call.
Respond in the same language the caller uses."""


async def get_response(history: list, user_text: str, timeout: float = 8.0) -> str:
    history.append({"role": "user", "content": user_text})

    payload = {
        "model": "gpt-4o-mini",
        "messages": [{"role": "system", "content": SYSTEM_PROMPT}] + history,
        "max_tokens": 150,
        "temperature": 0.7,
    }

    try:
        async with aiohttp.ClientSession() as session:
            async with asyncio.timeout(timeout):
                async with session.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
                    json=payload
                ) as resp:
                    resp.raise_for_status()
                    data = await resp.json()
                    reply = data["choices"][0]["message"]["content"].strip()
                    history.append({"role": "assistant", "content": reply})
                    return reply
    except asyncio.TimeoutError:
        logger.error("LLM timeout")
        return "Scusa, puoi ripetere?"
    except Exception as e:
        logger.error(f"LLM error: {e}")
        return "Scusa, si è verificato un problema."
