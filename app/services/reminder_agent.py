from typing import Dict, Optional
import asyncio
import re
from app.repositories.reminders import ReminderRepository
from app.services.enhanced_reminder_service import enhanced_reminder
from app.llm_client import LLMClient


class ReminderAgent:
    def __init__(self) -> None:
        self._user_schedules: Dict[str, Dict] = {}
        self.repo = ReminderRepository()
        self.llm = LLMClient()

    async def handle(self, user_id: str, text: str) -> Dict:
        """
        Handle reminder creation request.
        Returns a dict with 'reply' and 'reminder_info' keys.
        """
        # Extract reminder details using LLM
        reminder_info = await self._extract_reminder_info(text)
        
        if not reminder_info:
            return {
                "reply": "I'd be happy to set a reminder for you! Please tell me what you need to be reminded about and when. For example: 'Remind me to take my blood pressure medication at 8 AM'",
                "reminder_created": False
            }
        
        reminder_text = reminder_info.get("text", "medication")
        reminder_time = reminder_info.get("time", "08:00")
        
        # Save reminder to database
        reminder_id = self.repo.add(user_id=user_id, text=reminder_text, time=reminder_time)
        
        # Send comprehensive reminder using all available methods
        try:
            result = await enhanced_reminder.send_comprehensive_reminder(
                user_id=user_id,
                reminder_text=reminder_text,
                reminder_time=reminder_time,
                user_name="User"
            )
            
            if result["overall_success"]:
                methods = list(result['notifications'].keys())
                methods_str = ", ".join(methods)
                reply = f"✅ I've set your reminder for '{reminder_text}' at {reminder_time}. I'll notify you via {methods_str}."
            else:
                reply = f"✅ I saved your reminder for '{reminder_text}' at {reminder_time}, but there were issues with some notification methods. Please check your settings."
                
        except Exception as e:
            reply = f"✅ I saved your reminder for '{reminder_text}' at {reminder_time}, but encountered an error sending notifications: {str(e)}"
        
        return {
            "reply": reply,
            "reminder_created": True,
            "reminder_info": {
                "id": reminder_id,
                "text": reminder_text,
                "time": reminder_time,
                "user_id": user_id
            }
        }
    
    async def _extract_reminder_info(self, text: str) -> Dict:
        """Extract reminder text and time from user message using LLM."""
        prompt = f"""Extract the reminder information from this message. Return ONLY a JSON object with "text" and "time" fields.
        
Examples:
User: "Remind me to take my medication at 8 AM"
Response: {{"text": "take medication", "time": "08:00"}}

User: "I need to take my blood pressure pill at 2 PM"
Response: {{"text": "take blood pressure pill", "time": "14:00"}}

User: "Remind me to drink water at 10 AM"
Response: {{"text": "drink water", "time": "10:00"}}

User message: "{text}"
Response (JSON only):"""
        
        try:
            response = await self.llm.chat(
                "You extract reminder information from user messages and return JSON.",
                prompt,
                temperature=0.2
            )
            
            if response:
                # Try to parse JSON from response
                import json
                # Remove markdown code blocks if present
                response = response.strip()
                if response.startswith("```"):
                    response = response.split("```")[1]
                    if response.startswith("json"):
                        response = response[4:]
                response = response.strip()
                
                reminder_data = json.loads(response)
                return reminder_data
        except Exception as e:
            print(f"[ReminderAgent] Error extracting reminder info: {e}")
        
        # Fallback: simple regex extraction
        return self._extract_reminder_fallback(text)
    
    def _extract_reminder_fallback(self, text: str) -> Dict:
        """Fallback method using regex to extract reminder info."""
        # Look for time patterns
        time_patterns = [
            r'(\d{1,2})\s*(AM|PM|am|pm)',
            r'(\d{1,2}):(\d{2})\s*(AM|PM|am|pm)?',
            r'at\s+(\d{1,2})',
        ]
        
        reminder_time = "08:00"  # default
        for pattern in time_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                if ':' in match.group(0):
                    reminder_time = match.group(0).upper()
                else:
                    hour = int(match.group(1))
                    period = match.group(2) if len(match.groups()) > 1 and match.group(2) else "AM"
                    if period.upper() == "PM" and hour != 12:
                        hour += 12
                    reminder_time = f"{hour:02d}:00"
                break
        
        # Extract reminder text (everything before "at" or time)
        reminder_text = text
        if "remind" in text.lower():
            # Extract text after "remind me to"
            match = re.search(r'remind\s+me\s+to\s+(.+?)(?:\s+at\s+|$)', text, re.IGNORECASE)
            if match:
                reminder_text = match.group(1).strip()
        
        return {"text": reminder_text, "time": reminder_time}

    def set_user_contact_info(self, user_id: str, phone_number: str = None, email_address: str = None):
        """Set user contact information for notifications."""
        enhanced_reminder.set_user_preferences(
            user_id=user_id,
            phone_number=phone_number,
            email_address=email_address,
            enable_local_voice=True,
            enable_twilio_calls=phone_number is not None,
            enable_email=email_address is not None
        )
        return f"Contact information updated for user {user_id}"

    async def send_test_reminder(self, user_id: str) -> str:
        """Send a test reminder to verify all notification systems."""
        try:
            result = await enhanced_reminder.send_comprehensive_reminder(
                user_id=user_id,
                reminder_text="This is a test reminder from MediAssist",
                reminder_time="Now",
                user_name="Test User"
            )
            
            if result["overall_success"]:
                return f"Test reminder sent successfully using {len(result['notifications'])} notification methods."
            else:
                return "Test reminder had issues. Please check your notification settings and try again."
                
        except Exception as e:
            return f"Test reminder failed: {str(e)}"

    def get_notification_status(self, user_id: str) -> Dict:
        """Get the status of all notification services for a user."""
        preferences = enhanced_reminder.get_user_preferences(user_id)
        service_status = enhanced_reminder.get_service_status()
        
        return {
            "user_preferences": preferences,
            "service_status": service_status,
            "user_id": user_id
        }


