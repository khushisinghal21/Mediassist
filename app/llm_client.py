import asyncio
from typing import Optional
import base64
import logging

from app.config import get_settings

try:
    import google.generativeai as genai
except Exception:  # pragma: no cover
    genai = None  # type: ignore

logger = logging.getLogger(__name__)

class LLMClient:
    def __init__(self) -> None:
        settings = get_settings()
        self.model = settings.model_name
        self.enabled = bool(settings.gemini_api_key and genai is not None)
        if self.enabled:
            genai.configure(api_key=settings.gemini_api_key)
            # Confirm the SDK class name in your environment — adjust if needed.
            self._model = genai.GenerativeModel(self.model)
        else:
            self._model = None

    async def _generate_blocking(self, *args, **kwargs):
        """Helper to run blocking generate_content in threadpool."""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, lambda: self._model.generate_content(*args, **kwargs))

    async def chat(self, system: str, user: str, temperature: float = 0.2, max_output_tokens: int = 512) -> Optional[str]:
        """Return generated text or None on failure."""
        if not self.enabled or self._model is None:
            logger.debug("[LLM] Not enabled or model is None")
            return None

        # Build prompt or message list depending on SDK expectations.
        # If your SDK expects a single prompt string:
        prompt = f"System: {system}\nUser: {user}"
        gen_kwargs = {
            "prompt": prompt,
            "generation_config": {"temperature": temperature, "max_output_tokens": max_output_tokens}
        }

        try:
            resp = await self._generate_blocking(prompt, generation_config=gen_kwargs["generation_config"])
            # SDK response object shape may differ — confirm in your environment
            result = getattr(resp, "text", None) or getattr(resp, "output_text", None)
            if result:
                logger.debug(f"[LLM] Gemini response received: {result[:100]}...")
                return result.strip()
            logger.debug("[LLM] Gemini returned empty response")
            return None
        except Exception as e:
            logger.exception("Error calling Gemini generate_content")
            return None

    async def speech_to_text(self, audio_data: bytes, mime_type: str = "audio/wav", max_output_tokens: int = 1024) -> Optional[str]:
        """Convert speech audio to text using Gemini API (non-blocking)."""
        if not self.enabled or self._model is None:
            return None

        try:
            # Convert audio to base64 (SDK may accept bytes directly; check docs)
            audio_base64 = base64.b64encode(audio_data).decode("utf-8")
            audio_content = {
                "mime_type": mime_type,
                "data": audio_base64
            }

            # Many SDKs want a request object or a list of messages/parts.
            # If generate_content supports multimodal parts, pass what the SDK expects.
            content_parts = [
                "Please transcribe this audio to text. Return only the transcribed text with no commentary.",
                audio_content,
            ]

            resp = await self._generate_blocking(content_parts, generation_config={"temperature": 0.1, "max_output_tokens": max_output_tokens})
            result = getattr(resp, "text", None) or getattr(resp, "output_text", None)
            if not result:
                logger.debug("Speech-to-text: empty result")
                return None

            text = result.strip()
            # Basic cleanup
            if text.lower().startswith("transcript:") or text.lower().startswith("the audio says:"):
                text = text.split(":", 1)[1].strip()
            return text
        except Exception as e:
            logger.exception("Speech-to-text error")
            return None
