from fastapi import APIRouter, UploadFile, File, Form
from pydantic import BaseModel
import base64
import logging

from app.services.orchestrator import ConversationOrchestrator
from app.llm_client import LLMClient
from app.services.voice_distress_detector import get_voice_detector

logger = logging.getLogger(__name__)

# Global inactivity check-in service (will be set from main.py)
inactivity_checkin_service = None


router = APIRouter(tags=["chat"])
orchestrator = ConversationOrchestrator()
llm_client = LLMClient()


class ChatRequest(BaseModel):
    user_id: str
    message: str


@router.post("/chat")
async def chat_endpoint(req: ChatRequest):
    # Record user activity
    if inactivity_checkin_service:
        await inactivity_checkin_service.record_user_activity(req.user_id)
    
    reply, meta = await orchestrator.handle_message(user_id=req.user_id, text=req.message)
    return {"reply": reply, "meta": meta}


@router.post("/chat/speech")
async def speech_chat_endpoint(
    audio_file: UploadFile = File(...),
    user_id: str = Form(...)
):
    """Process speech input and return chat response with voice-based distress detection."""
    try:
        # Read the audio file
        audio_data = await audio_file.read()
        
        # Get the MIME type from the uploaded file
        mime_type = audio_file.content_type or "audio/wav"
        
        # Voice-based distress detection (using Wav2Vec2 + Logistic Regression)
        voice_distress_score = 0.0
        voice_distress_meta = {}
        try:
            voice_detector = get_voice_detector()
            voice_result = voice_detector.predict(audio_data)
            voice_distress_score = voice_result.get("distress_probability", 0.0)
            voice_distress_meta = {
                "voice_distress_detected": voice_result.get("is_distress", False),
                "voice_distress_probability": voice_distress_score,
                "voice_confidence": voice_result.get("confidence", 0.0)
            }
            logger.info(f"[VOICE_DISTRESS] Score: {voice_distress_score:.3f}, Detected: {voice_result.get('is_distress', False)}")
        except Exception as e:
            logger.warning(f"Voice distress detection failed: {e}")
            voice_distress_meta = {"error": str(e)}
        
        # Convert speech to text using Gemini
        transcribed_text = await llm_client.speech_to_text(audio_data, mime_type)
        
        if not transcribed_text:
            return {
                "reply": "Sorry, I couldn't understand the audio. Please try speaking more clearly or use text input.",
                "meta": {"error": "speech_recognition_failed", **voice_distress_meta}
            }
        
        # Record user activity
        if inactivity_checkin_service:
            await inactivity_checkin_service.record_user_activity(user_id)
        
        # Process the transcribed text through the normal chat flow
        # Pass voice distress score to orchestrator for combined analysis
        reply, meta = await orchestrator.handle_message(
            user_id=user_id, 
            text=transcribed_text,
            voice_distress_score=voice_distress_score  # Pass voice distress score
        )
        
        # Add the transcribed text and voice distress info to the response
        meta["transcribed_text"] = transcribed_text
        meta["input_type"] = "speech"
        meta["voice_distress"] = voice_distress_meta
        
        # Combine voice and text distress scores (weighted average)
        text_distress_score = meta.get("health", {}).get("distress_score", 0.0)
        if voice_distress_score > 0 or text_distress_score > 0:
            # Weight: 60% voice, 40% text (voice is more direct indicator)
            combined_score = (voice_distress_score * 0.6) + (text_distress_score * 0.4)
            meta["combined_distress_score"] = combined_score
            meta["health"]["distress_score"] = max(combined_score, text_distress_score)  # Use higher score
        
        return {"reply": reply, "meta": meta}
        
    except Exception as e:
        logger.exception("Error processing speech input")
        return {
            "reply": f"Sorry, there was an error processing your speech input: {str(e)}",
            "meta": {"error": "processing_error", "details": str(e)}
        }


