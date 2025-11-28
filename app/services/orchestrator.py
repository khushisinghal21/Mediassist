from typing import Dict, Tuple
import re

from app.services.reminder_agent import ReminderAgent
from app.services.health_monitor_agent import HealthMonitorAgent
from app.services.distress_detector import analyze_emotion, has_distress_keyword, calculate_distress_score
from app.services.realtime_data_collector import RealTimeDataCollector
from app.services.companion_agent import CompanionAgent
from app.services.knowledge_agent import KnowledgeAgent
from app.services.voice_alarm_service import voice_alarm
from app.services.family_connect_agent import FamilyConnectAgent
from app.services.caregiver_alert_service import CaregiverAlertService
from app.llm_client import LLMClient


class ConversationOrchestrator:
    def __init__(self) -> None:
        self.reminder = ReminderAgent()
        self.health = HealthMonitorAgent()  # Keep as fallback
        self.data_collector = RealTimeDataCollector()  # Real-time data collection
        # Note: ContinuousLearningManager requires ml_detector, so we'll disable it for now
        # self.learning_manager = ContinuousLearningManager(self.ml_detector, self.data_collector)
        self.companion = CompanionAgent()
        self.knowledge = KnowledgeAgent()
        self.family = FamilyConnectAgent()
        self.caregiver_alert = CaregiverAlertService()  # Caregiver alert service
        self.llm = LLMClient()
        
        # Start real-time data collection
        self.data_collector.start_collection()

    async def handle_message(self, user_id: str, text: str, voice_distress_score: float = 0.0) -> Tuple[str, Dict]:
        intent = await self._llm_intent(text) or self._infer_intent(text)
        print(f"[ORCH] Detected intent: {intent} for message: {text}")
        
        # Use Hugging Face emotion-based distress detection (distress_detector.py)
        sentiment_label = None
        sentiment_confidence = None
        try:
            # Use distress_detector.py functions
            emotion_label, emotion_score = analyze_emotion(text)
            keyword_match = has_distress_keyword(text)
            text_distress_score = calculate_distress_score(emotion_label, emotion_score, keyword_match)
            
            # Combine voice and text distress scores if voice score is available
            if voice_distress_score > 0:
                # Weighted combination: 60% voice, 40% text (voice is more direct indicator)
                distress_score = (voice_distress_score * 0.6) + (text_distress_score * 0.4)
                print(f"[DISTRESS] Voice: {voice_distress_score:.2f}, Text: {text_distress_score:.2f}, Combined: {distress_score:.2f}")
            else:
                distress_score = text_distress_score
            
            distress_level = self._get_distress_level(distress_score)
            
            # Map emotion to sentiment for compatibility
            sentiment_label = emotion_label
            sentiment_confidence = emotion_score
            
            # Calculate confidence based on emotion score and keyword match
            if keyword_match and emotion_label in {"fear", "sadness", "anger", "disgust"}:
                confidence = min(0.95, emotion_score + 0.2)  # Higher confidence with both
            elif keyword_match:
                confidence = 0.75  # Keyword match but not distress emotion
            elif emotion_label in {"fear", "sadness", "anger", "disgust"}:
                confidence = emotion_score
            else:
                confidence = 0.5  # Lower confidence for neutral emotions
            
            print(f"[DISTRESS] emotion={emotion_label} ({emotion_score:.2f}) keyword={keyword_match} distress={distress_score:.2f} level={distress_level} confidence={confidence:.2f}")
            
            # Check if distress threshold is met and send caregiver alert
            # Send email for Moderate distress (0.4 < score < 0.6)
            # Critical and High cases will send emails in their specific handling sections below
            if 0.4 < distress_score < 0.6:
                print(f"[ORCH] 🚨 Moderate distress detected! Sending caregiver email alert...")
                email_result = await self.caregiver_alert.send_distress_alert(
                    user_id=user_id,
                    text=text,
                    sentiment_label=sentiment_label,
                    sentiment_confidence=sentiment_confidence,
                    distress_score=distress_score,
                    distress_level=distress_level
                )
                if email_result.get("success"):
                    print(f"[ORCH] ✅ Caregiver email alert sent successfully")
                else:
                    print(f"[ORCH] ⚠️ Failed to send caregiver email: {email_result.get('error', 'Unknown error')}")
                
                # Also notify family
                self.family.queue_update(
                    user_id,
                    f"Distress alert: {emotion_label} ({sentiment_confidence:.1%} confidence) - {distress_level} level"
                )
            elif distress_score >= 0.6:
                # High/Critical distress - will be handled in specific sections below
                # Just notify family here
                self.family.queue_update(
                    user_id,
                    f"Distress alert: {emotion_label} ({sentiment_confidence:.1%} confidence) - {distress_level} level"
                )
        except Exception as e:
            print(f"[DISTRESS] Error in distress detection, falling back to rule-based: {e}")
            distress_score = await self.health.analyze(text)
            distress_level = self._get_distress_level(distress_score)
            confidence = 0.5  # Low confidence for fallback
        
        meta = {
            "intent": intent, 
            "health": {"distress_score": distress_score},
            "ml_confidence": confidence,
            "detection_method": "huggingface" if confidence > 0.5 else "rule_based",
            "sentiment": sentiment_label,
            "sentiment_confidence": sentiment_confidence
        }
        agent_name = "companion"

        # Enhanced agent selection - prioritize intent over distress for medical questions
        # First check for specific intents (reminder, knowledge) before distress
        if intent == "reminder":
            print(f"[ORCH] Reminder intent detected for: {text}")
            agent_name = "reminder-assistant"
            reminder_result = await self.reminder.handle(user_id=user_id, text=text)
            # Handle both old string response and new dict response
            if isinstance(reminder_result, dict):
                reply = reminder_result.get("reply", "Reminder processed.")
                if reminder_result.get("reminder_created"):
                    meta["reminder_created"] = True
                    meta["reminder_info"] = reminder_result.get("reminder_info", {})
                    print(f"[ORCH] Reminder created: {meta['reminder_info']}")
            else:
                reply = reminder_result
        elif intent == "knowledge":
            agent_name = "health-knowledge"
            reply = await self.knowledge.handle(user_id=user_id, text=text)
        # Adjust distress thresholds - require higher confidence for high/critical alerts
        elif distress_score >= 0.8 and confidence >= 0.85:  # Critical distress - require high confidence
            print(f"[ORCH] 🚨🚨 CRITICAL EMERGENCY DETECTED! Activating emergency protocols...")
            # Send emergency email alert (in addition to the one sent above)
            await self.caregiver_alert.send_distress_alert(
                user_id=user_id,
                text=text,
                sentiment_label=sentiment_label,
                sentiment_confidence=sentiment_confidence,
                distress_score=distress_score,
                distress_level="Critical"
            )
            await self._notify_emergency(user_id=user_id, text=text)
            self.family.queue_update(user_id, f"CRITICAL distress detected (score: {distress_score:.2f}); emergency protocols activated immediately.")
            agent_name = "emergency-response"
            distress_context = {
                'distress_score': distress_score,
                'distress_level': "Critical",
                'sentiment': sentiment_label,
                'confidence': confidence
            }
            # Pass actual user message with emergency context
            emergency_prompt = f"{text}\n\n[SYSTEM: CRITICAL EMERGENCY DETECTED - The user needs immediate help. Respond with urgency while staying calm and supportive. Ask about their location if not mentioned.]"
            result = await self.companion.chat(emergency_prompt, distress_context=distress_context)
            reply = result.get("response", "Emergency services have been alerted. Help is on the way.")
        elif distress_score >= 0.6 and confidence >= 0.80:  # High distress - require higher confidence
            print(f"[ORCH] 🚨 HIGH DISTRESS DETECTED! Sending urgent caregiver alert...")
            # Ensure email is sent for high distress (may have been sent above, but ensure it's sent with High level)
            await self.caregiver_alert.send_distress_alert(
                user_id=user_id,
                text=text,
                sentiment_label=sentiment_label,
                sentiment_confidence=sentiment_confidence,
                distress_score=distress_score,
                distress_level="High"
            )
            await self._notify_emergency(user_id=user_id, text=text)
            self.family.queue_update(user_id, f"High medical distress detected (score: {distress_score:.2f}); urgent monitoring and family alert activated.")
            agent_name = "medical-emergency"
            distress_context = {
                'distress_score': distress_score,
                'distress_level': "High",
                'sentiment': sentiment_label,
                'confidence': confidence
            }
            result = await self.companion.chat(text, distress_context=distress_context)
            reply = result.get("response", "I'm here to help. Please tell me more about what you're experiencing.")
        # If high distress but low confidence, downgrade to moderate
        elif distress_score >= 0.6 and confidence < 0.80:
            distress_score = 0.45  # Downgrade to moderate
            agent_name = "medical-support"
            distress_context = {
                'distress_score': distress_score,
                'distress_level': 'Moderate',
                'sentiment': sentiment_label
            }
            result = await self.companion.chat(text, distress_context=distress_context)
            reply = result.get("response", "I'm here to help if you need anything.")
        elif distress_score >= 0.4:  # Medium distress - medical monitoring
            self.family.queue_update(user_id, f"Moderate distress detected (score: {distress_score:.2f}); monitoring increased.")
            agent_name = "medical-support"
            distress_context = {
                'distress_score': distress_score,
                'distress_level': distress_level,
                'sentiment': sentiment_label
            }
            result = await self.companion.chat(text, distress_context=distress_context)
            reply = result.get("response", "I'm here to help. Let's assess your situation.")
        elif distress_score >= 0.2:  # Low distress - gentle support
            agent_name = "gentle-companion"
            distress_context = {
                'distress_score': distress_score,
                'distress_level': distress_level,
                'sentiment': sentiment_label
            }
            result = await self.companion.chat(text, distress_context=distress_context)
            reply = result.get("response", "I'm here to listen and support you.")
        else:
            # Very low distress or normal conversation
            agent_name = "companion"
            # Still pass context even for normal conversation
            distress_context = {
                'distress_score': distress_score,
                'distress_level': distress_level,
                'sentiment': sentiment_label
            } if distress_score > 0 else None
            result = await self.companion.chat(text, distress_context=distress_context)
            reply = result.get("response", "Hello! How can I help you today?")
        
        meta["agent"] = agent_name
        meta["distress_level"] = self._get_distress_level(distress_score)
        
        # Log real-time interaction for continuous learning
        self.data_collector.log_interaction(
            user_id=user_id,
            text=text,
            distress_score=distress_score,
            distress_level=meta["distress_level"],
            confidence=confidence,
            agent_used=agent_name,
            emotion_label=sentiment_label,
            emotion_score=sentiment_confidence
        )
        
        print(f"[ORCH] intent={intent} agent={agent_name} distress={distress_score:.2f} level={meta['distress_level']}")
        return reply, meta

    def _infer_intent(self, text: str) -> str:
        t = text.lower()
        # Knowledge intent - health questions, information seeking (CHECK FIRST before distress)
        if any(k in t for k in ["what is", "what are", "how to", "should i", "can i", "suggest", "recommend", "medication", "medicine", "take for", "help with", "treatment for", "what helps", "side effect", "side effects", "dose", "dosage", "blood pressure", "symptoms", "treatment", "causes", "mean", "definition"]):
            return "knowledge"
        # Reminder intent - medication schedules, appointments (EXPANDED for voice input)
        reminder_keywords = [
            "remind", "reminder", "remind me", "set a reminder", "set reminder",
            "pill", "pills", "medication", "medicine", "meds",
            "schedule", "alarm", "time to", "when do i", "when should i",
            "tell me to", "notify me", "wake me", "call me",
            "in the morning", "in the afternoon", "in the evening", "at night",
            "am", "pm", "o'clock", "oclock"
        ]
        # Check for reminder patterns (more lenient - don't require both keyword and time)
        has_reminder_keyword = any(k in t for k in reminder_keywords)
        has_time_reference = bool(re.search(r'\d+\s*(am|pm|:|\s*o\'?clock|\s*morning|\s*afternoon|\s*evening|\s*night)', t, re.IGNORECASE))
        # Check for "remind me to" pattern (strong indicator)
        has_remind_pattern = bool(re.search(r'remind\s+me\s+to|set\s+a?\s*reminder|notify\s+me|tell\s+me\s+to', t, re.IGNORECASE))
        # Check for medication + time pattern
        has_medication_time = bool(re.search(r'(medication|medicine|pill|pills|meds).*?(at|am|pm|\d+)', t, re.IGNORECASE))
        
        # If it has "remind" pattern, it's definitely a reminder
        if has_remind_pattern:
            return "reminder"
        # If it has reminder keyword and time reference, it's a reminder
        if has_reminder_keyword and has_time_reference:
            return "reminder"
        # If it mentions medication and time, likely a reminder
        if has_medication_time:
            return "reminder"
        # Just reminder keyword without time might still be a reminder (user will clarify)
        if has_reminder_keyword and not any(k in t for k in ["what", "how", "why", "when is", "what is"]):
            return "reminder"
        # Distress intent - emergencies, severe pain, urgent help (but NOT simple medical questions)
        if any(k in t for k in ["emergency", "fall", "fell", "can't breathe", "distress", "bleeding", "chest pain", "help me", "911", "urgent", "severe pain", "can't move"]):
            return "distress"
        # Greeting
        if re.search(r"\b(hi|hello|hey|good morning|good afternoon|good evening|greetings)\b", t):
            return "companion"
        return "companion"

    async def _llm_intent(self, text: str) -> str | None:
        prompt = (
            "Classify the user's message into one of: reminder, distress, knowledge, companion. "
            "IMPORTANT RULES:\n"
            "- If the user wants to be reminded about something (medication, appointment, task) at a specific time, classify as 'reminder'\n"
            "- If the user is asking for medical information, medications, or treatment advice, classify as 'knowledge'\n"
            "- Only classify as 'distress' if they are in immediate danger or having an emergency\n"
            "- Examples of REMINDER: 'remind me to take my pill at 8am', 'set a reminder for medication at 2pm', 'I need to take medicine at 10'\n"
            "Message: " + text
        )
        out = await self.llm.chat("You are a short intent classifier. Return only the intent word: reminder, distress, knowledge, or companion.", prompt)
        if not out:
            return None
        cleaned = out.strip().lower()
        for label in ["reminder", "distress", "knowledge", "companion"]:
            if label in cleaned:
                return label
        return None

    def _get_distress_level(self, score: float) -> str:
        """Convert distress score to human-readable level."""
        if score >= 0.8:
            return "Critical"
        elif score >= 0.6:
            return "High"
        elif score >= 0.4:
            return "Moderate"
        elif score >= 0.2:
            return "Low"
        elif score >= 0.1:
            return "Mild"
        else:
            return "Normal"

    async def _notify_emergency(self, user_id: str, text: str) -> None:
        """Emergency notification: triggers voice alarm and ensures email alert is sent.
        This method is called for Critical and High distress cases.
        """
        try:
            # Trigger voice alarm for immediate local attention
            message = (
                "Emergency detected. Please seek immediate help or call emergency services. "
                f"User {user_id} reported: {text}"
            )
            voice_alarm.play_alarm_and_speak(message, prefer_cloud=False)
            print(f"[ORCH] 🔊 Voice alarm activated for emergency")
        except Exception as e:
            print(f"[ORCH] ⚠️ Voice alarm failed: {e}")
        
        # Note: Email alerts are sent separately in the main handle_message flow
        # to ensure they're sent with proper distress level context


