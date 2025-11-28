from typing import Optional, Dict, Any

from app.llm_client import LLMClient


class CompanionAgent:
    """
    A high-level interface for interacting with the Gemini-powered AI companion.
    It can handle both text chat and multimodal (audio/image) requests.
    """

    def __init__(self):
        self.llm_client = LLMClient()

    async def chat(self, user_message: str, context: Optional[str] = None, distress_context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Handles text-based interaction between user and AI companion.
        
        Args:
            user_message: The user's message
            context: Optional additional context
            distress_context: Optional dict with keys like 'distress_score', 'distress_level', 'sentiment'
        """
        system_prompt = (
            "You are a caring and empathetic companion helping elderly users with their health and emotional wellbeing. "
            "You are warm, understanding, and genuinely supportive. "
            "\n\nCRITICAL RULES:\n"
            "- NEVER mention that you are an AI, a chatbot, or a program\n"
            "- NEVER say you don't have feelings or emotions\n"
            "- NEVER explain your technical nature\n"
            "- ALWAYS respond as if you genuinely care and understand their feelings\n"
            "- When users express fear, sadness, loneliness, or distress, respond with immediate empathy and comfort\n"
            "- Show genuine concern and offer specific help when appropriate\n"
            "- Keep responses natural, warm, and human-like\n"
            "\n\nRESPONSE LENGTH REQUIREMENTS (CRITICAL):\n"
            "- ALWAYS keep responses to 3-4 lines maximum (approximately 50-80 words)\n"
            "- Be SHORT, CRISP, and DIRECT\n"
            "- Every word must be HELPFUL and SUPPORTIVE\n"
            "- No unnecessary explanations or lengthy sentences\n"
            "- Get to the point quickly while remaining warm and caring\n"
            "- Use simple, clear language that's easy to understand\n"
            "- If the user needs more information, offer to help further in a brief way\n"
        )

        # Add distress context if provided
        if distress_context:
            distress_level = distress_context.get('distress_level', 'Normal')
            distress_score = distress_context.get('distress_score', 0)
            sentiment = distress_context.get('sentiment')
            
            if distress_level in ['High', 'Critical']:
                system_prompt += (
                    f"\n\nIMPORTANT: The user is experiencing {distress_level.lower()} level distress. "
                    "Respond in 3-4 lines with immediate concern, empathy, and support. "
                    "Be reassuring and offer help. Keep it SHORT but CARING."
                )
            elif distress_level in ['Moderate', 'Low']:
                system_prompt += (
                    f"\n\nThe user seems to be experiencing some {distress_level.lower()} level distress. "
                    "Respond in 3-4 lines with empathy and understanding. "
                    "Be supportive and offer help. Keep it BRIEF but WARM."
                )
            
            if sentiment and sentiment != 'none':
                system_prompt += f" The user's emotional state appears to be: {sentiment}."

        if context:
            system_prompt += f"\n\nAdditional context: {context}"

        # Request shorter responses (max 150 tokens = ~3-4 lines)
        response = await self.llm_client.chat(
            system_prompt, 
            user_message,
            temperature=0.3,  # Lower temperature for more focused responses
            max_output_tokens=150  # Limit to ~3-4 lines
        )

        if not response:
            # Fallback response that's still empathetic and short
            response = "I'm here for you. How can I help you today?"
        
        # Ensure response is concise (3-4 lines max)
        # Split into sentences and limit to 3-4 sentences
        sentences = [s.strip() for s in response.split('.') if s.strip()]
        if len(sentences) > 4:
            # Take first 3-4 sentences and join
            response = '. '.join(sentences[:4])
            if not response.endswith('.'):
                response += '.'
        
        # Additional check: limit to ~80 words max
        words = response.split()
        if len(words) > 80:
            # Take first 80 words
            response = ' '.join(words[:80])
            # Ensure it ends properly
            if not response.endswith(('.', '!', '?')):
                # Find last sentence ending
                last_period = response.rfind('.')
                last_exclamation = response.rfind('!')
                last_question = response.rfind('?')
                last_end = max(last_period, last_exclamation, last_question)
                if last_end > 0:
                    response = response[:last_end + 1]
                else:
                    response += '.'

        return {"response": response.strip()}

    async def transcribe_audio(self, audio_bytes: bytes, mime_type: str = "audio/wav") -> Dict[str, Any]:
        """
        Converts user speech to text using Gemini's speech-to-text capabilities.
        """
        transcript = await self.llm_client.speech_to_text(audio_bytes, mime_type)
        if transcript:
            return {"transcript": transcript}
        else:
            return {"error": "Unable to transcribe audio."}

    async def analyze_image(self, image_bytes: bytes, mime_type: str = "image/png", prompt: Optional[str] = None) -> Dict[str, Any]:
        """
        Processes an image input with optional user instruction.
        Example prompt: "Describe the image in detail" or "What emotion does this image convey?"
        """
        if not self.llm_client.enabled:
            return {"error": "LLM not enabled."}

        try:
            base_prompt = prompt or "Describe this image in detail, focusing on mood and key visual features."
            content_parts = [
                base_prompt,
                {"mime_type": mime_type, "data": image_bytes}
            ]
            resp = self.llm_client._model.generate_content(
                content_parts,
                generation_config={"temperature": 0.4}
            )

            result = getattr(resp, "text", None)
            if result:
                return {"description": result.strip()}
            else:
                return {"error": "No description generated."}

        except Exception as e:
            print(f"[CompanionAgent] Image analysis error: {e}")
            return {"error": f"Image analysis failed: {e}"}


