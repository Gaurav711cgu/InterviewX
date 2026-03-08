"""
InterviewX — Avatar Service
D-ID Streaming API + ElevenLabs TTS for AI avatar delivery
"""
import httpx
import base64
from utils.config import settings
from utils.database import get_redis


DID_API     = "https://api.d-id.com"
ELEVEN_API  = "https://api.elevenlabs.io/v1"

HEADERS_DID = {
    "Authorization": f"Basic {settings.DID_API_KEY}",
    "Content-Type":  "application/json",
}
HEADERS_ELEVEN = {
    "xi-api-key":    settings.ELEVENLABS_API_KEY,
    "Content-Type":  "application/json",
}


async def speak_question(session_id: str, question_text: str) -> dict:
    """
    Pipeline:
    1. Convert question text → audio via ElevenLabs TTS
    2. Send audio → D-ID to animate the avatar
    3. Store D-ID stream URL in Redis for frontend to consume
    """
    # Step 1: Text → Speech
    audio_b64 = await _tts_elevenlabs(question_text)

    # Step 2: Speech → Animated Avatar
    stream_url = await _did_stream(audio_b64, question_text)

    # Step 3: Publish to Redis so frontend WebSocket picks it up
    redis = await get_redis()
    await redis.publish(
        f"session:{session_id}:avatar",
        stream_url,
    )
    return {"stream_url": stream_url}


async def _tts_elevenlabs(text: str) -> str:
    """Convert text to speech audio via ElevenLabs. Returns base64 audio."""
    payload = {
        "text": text,
        "model_id": "eleven_monolingual_v1",
        "voice_settings": {
            "stability": 0.75,
            "similarity_boost": 0.85,
        },
    }
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(
            f"{ELEVEN_API}/text-to-speech/{settings.ELEVENLABS_VOICE_ID}",
            headers=HEADERS_ELEVEN,
            json=payload,
        )
        resp.raise_for_status()
        return base64.b64encode(resp.content).decode("utf-8")


async def _did_stream(audio_b64: str, question_text: str) -> str:
    """Send audio to D-ID and get back a streaming video URL for the avatar."""
    payload = {
        "source_url": f"https://api.d-id.com/images/{settings.DID_PRESENTER_ID}",
        "script": {
            "type": "audio",
            "audio_url": f"data:audio/mpeg;base64,{audio_b64}",
            "subtitles": False,
        },
        "config": {
            "stitch": True,
            "fluent": True,
            "pad_audio": 0.0,
        },
        "presenter_config": {
            "crop": {"type": "wide"},
        },
    }
    async with httpx.AsyncClient(timeout=30) as client:
        # Create the talk
        resp = await client.post(
            f"{DID_API}/talks",
            headers=HEADERS_DID,
            json=payload,
        )
        resp.raise_for_status()
        talk_id = resp.json()["id"]

        # Poll until ready (typically 3-8s)
        for _ in range(20):
            status_resp = await client.get(
                f"{DID_API}/talks/{talk_id}",
                headers=HEADERS_DID,
            )
            data = status_resp.json()
            if data.get("status") == "done":
                return data["result_url"]
            if data.get("status") == "error":
                raise RuntimeError(f"D-ID error: {data.get('error')}")
            import asyncio
            await asyncio.sleep(0.5)

    raise TimeoutError("D-ID avatar generation timed out")
