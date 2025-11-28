"""
Enhanced Reminder Service for MediAssist
Integrates local voice, Twilio voice calls, and email notifications for comprehensive reminder delivery.
"""

import asyncio
from typing import Dict, List, Optional, Tuple
from datetime import datetime, time
from app.services.voice_alarm_service import voice_alarm
from app.services.twilio_service import twilio_voice
from app.services.email_service import email_service
from app.repositories.reminder_repository import reminder_repository


class EnhancedReminderService:
    """Enhanced service that combines multiple notification methods for medication reminders."""
    
    def __init__(self):
        self.repo = reminder_repository
        self.user_preferences = {}  # Store user notification preferences
        self.user_contacts = {}     # Store user phone numbers and email addresses
    
    def set_user_preferences(
        self, 
        user_id: str, 
        phone_number: Optional[str] = None,
        email_address: Optional[str] = None,
        enable_local_voice: bool = True,
        enable_twilio_calls: bool = True,
        enable_email: bool = True,
        enable_sound_alarm: bool = True
    ):
        """Set user notification preferences."""
        self.user_preferences[user_id] = {
            "phone_number": phone_number,
            "email_address": email_address,
            "enable_local_voice": enable_local_voice,
            "enable_twilio_calls": enable_twilio_calls,
            "enable_email": enable_email,
            "enable_sound_alarm": enable_sound_alarm
        }
    
    def get_user_preferences(self, user_id: str) -> Dict:
        """Get user notification preferences."""
        return self.user_preferences.get(user_id, {
            "phone_number": None,
            "email_address": None,
            "enable_local_voice": True,
            "enable_twilio_calls": False,
            "enable_email": False,
            "enable_sound_alarm": True
        })
    
    def create_reminder_message(self, reminder_text: str, user_name: Optional[str] = None) -> str:
        """Create a formatted reminder message for voice and email."""
        if user_name:
            return f"Hello {user_name}, this is your MediAssist reminder. {reminder_text}. Please take your medication as prescribed. Thank you."
        else:
            return f"This is your MediAssist reminder. {reminder_text}. Please take your medication as prescribed. Thank you."
    
    async def send_comprehensive_reminder(
        self, 
        user_id: str, 
        reminder_text: str,
        reminder_time: str,
        user_name: Optional[str] = None
    ) -> Dict:
        """
        Send a comprehensive reminder using all available notification methods.
        
        Args:
            user_id: User identifier
            reminder_text: The reminder message
            reminder_time: Time of the reminder
            user_name: Optional user name for personalization
            
        Returns:
            dict: Results from all notification methods
        """
        preferences = self.get_user_preferences(user_id)
        reminder_message = self.create_reminder_message(reminder_text, user_name)
        
        results = {
            "user_id": user_id,
            "reminder_text": reminder_text,
            "reminder_time": reminder_time,
            "timestamp": datetime.now().isoformat(),
            "notifications": {}
        }
        
        # 1. Local Voice Alarm (always try first for immediate feedback)
        if preferences.get("enable_local_voice", True):
            print(f"[EnhancedReminder] 🔔 Sending local voice reminder for {user_id}")
            voice_result = await self._send_local_voice_reminder(reminder_message, preferences.get("enable_sound_alarm", True))
            results["notifications"]["local_voice"] = voice_result
        
        # 2. Twilio Voice Call (if phone number available and enabled)
        if preferences.get("enable_twilio_calls", False) and preferences.get("phone_number"):
            print(f"[EnhancedReminder] 📞 Sending Twilio voice call for {user_id}")
            twilio_result = await self._send_twilio_reminder(preferences["phone_number"], reminder_message)
            results["notifications"]["twilio_voice"] = twilio_result
        
        # 3. Email Notification (if email address available and enabled)
        if preferences.get("enable_email", False) and preferences.get("email_address"):
            print(f"[EnhancedReminder] 📧 Sending email reminder for {user_id}")
            email_result = await self._send_email_reminder(
                preferences["email_address"], 
                reminder_text, 
                reminder_time, 
                user_name
            )
            results["notifications"]["email"] = email_result
        
        # Calculate overall success
        success_count = sum(1 for result in results["notifications"].values() if result.get("success", False))
        total_count = len(results["notifications"])
        
        results["overall_success"] = success_count > 0
        results["success_rate"] = success_count / total_count if total_count > 0 else 0
        
        print(f"[EnhancedReminder] ✅ Reminder sent to {user_id}: {success_count}/{total_count} notifications successful")
        
        return results
    
    async def _send_local_voice_reminder(self, message: str, include_alarm: bool = True) -> Dict:
        """Send local voice reminder."""
        try:
            if include_alarm:
                success = voice_alarm.play_alarm_and_speak(message, prefer_cloud=False)
            else:
                success = voice_alarm.speak_text(message, prefer_cloud=False)
            
            return {
                "success": success,
                "method": "local_voice_with_alarm" if include_alarm else "local_voice_only",
                "error": None if success else "Local voice reminder failed"
            }
        except Exception as e:
            return {
                "success": False,
                "method": "local_voice",
                "error": str(e)
            }
    
    async def _send_twilio_reminder(self, phone_number: str, message: str) -> Dict:
        """Send Twilio voice call reminder."""
        try:
            # Format phone number to E.164 format
            formatted_phone = twilio_voice.format_phone_number(phone_number)
            result = twilio_voice.make_voice_call(formatted_phone, message)
            
            return {
                "success": result["success"],
                "method": "twilio_voice_call",
                "call_sid": result.get("call_sid"),
                "error": result.get("error")
            }
        except Exception as e:
            return {
                "success": False,
                "method": "twilio_voice_call",
                "error": str(e)
            }
    
    async def _send_email_reminder(
        self, 
        email_address: str, 
        reminder_text: str, 
        reminder_time: str,
        user_name: Optional[str] = None
    ) -> Dict:
        """Send email reminder."""
        try:
            result = email_service.send_reminder_email(
                to_email=email_address,
                reminder_message=reminder_text,
                reminder_time=reminder_time,
                user_name=user_name,
                use_html=True
            )
            
            return {
                "success": result["success"],
                "method": "email",
                "message_id": result.get("message_id"),
                "error": result.get("error")
            }
        except Exception as e:
            return {
                "success": False,
                "method": "email",
                "error": str(e)
            }
    
    async def send_reminder_batch(self, reminders: List[Dict]) -> Dict:
        """
        Send reminders to multiple users.
        
        Args:
            reminders: List of reminder dictionaries with keys: user_id, reminder_text, reminder_time, user_name
            
        Returns:
            dict: Batch results
        """
        print(f"[EnhancedReminder] 📋 Sending batch reminders to {len(reminders)} users")
        
        batch_results = {
            "total_reminders": len(reminders),
            "successful_reminders": 0,
            "failed_reminders": 0,
            "results": []
        }
        
        for reminder in reminders:
            try:
                result = await self.send_comprehensive_reminder(
                    user_id=reminder["user_id"],
                    reminder_text=reminder["reminder_text"],
                    reminder_time=reminder["reminder_time"],
                    user_name=reminder.get("user_name")
                )
                
                batch_results["results"].append(result)
                
                if result["overall_success"]:
                    batch_results["successful_reminders"] += 1
                else:
                    batch_results["failed_reminders"] += 1
                    
            except Exception as e:
                batch_results["failed_reminders"] += 1
                batch_results["results"].append({
                    "user_id": reminder["user_id"],
                    "error": str(e),
                    "overall_success": False
                })
        
        batch_results["success_rate"] = batch_results["successful_reminders"] / batch_results["total_reminders"] if batch_results["total_reminders"] > 0 else 0
        
        print(f"[EnhancedReminder] 📊 Batch completed: {batch_results['successful_reminders']}/{batch_results['total_reminders']} reminders sent successfully")
        
        return batch_results
    
    def test_all_services(self, user_id: str, test_phone: Optional[str] = None, test_email: Optional[str] = None) -> Dict:
        """Test all available notification services."""
        print(f"[EnhancedReminder] 🧪 Testing all notification services for user {user_id}")
        
        test_results = {
            "user_id": user_id,
            "timestamp": datetime.now().isoformat(),
            "services": {}
        }
        
        # Test local voice service
        print("Testing local voice service...")
        try:
            voice_alarm.test_voice_system()
            test_results["services"]["local_voice"] = {
                "success": True,
                "status": voice_alarm.get_system_status()
            }
        except Exception as e:
            test_results["services"]["local_voice"] = {
                "success": False,
                "error": str(e)
            }
        
        # Test Twilio service
        print("Testing Twilio service...")
        try:
            test_results["services"]["twilio"] = {
                "success": twilio_voice.is_available(),
                "status": twilio_voice.get_service_status()
            }
            
            if test_phone and twilio_voice.is_available():
                test_call_result = twilio_voice.test_voice_call(test_phone)
                test_results["services"]["twilio"]["test_call"] = test_call_result
        except Exception as e:
            test_results["services"]["twilio"] = {
                "success": False,
                "error": str(e)
            }
        
        # Test email service
        print("Testing email service...")
        try:
            test_results["services"]["email"] = {
                "success": email_service.is_available(),
                "status": email_service.get_service_status()
            }
            
            if test_email and email_service.is_available():
                test_email_result = email_service.send_test_email(test_email)
                test_results["services"]["email"]["test_email"] = test_email_result
        except Exception as e:
            test_results["services"]["email"] = {
                "success": False,
                "error": str(e)
            }
        
        # Calculate overall test results
        successful_services = sum(1 for service in test_results["services"].values() if service.get("success", False))
        total_services = len(test_results["services"])
        
        test_results["overall_success"] = successful_services > 0
        test_results["success_rate"] = successful_services / total_services if total_services > 0 else 0
        
        print(f"[EnhancedReminder] 🧪 Test completed: {successful_services}/{total_services} services working")
        
        return test_results
    
    def get_service_status(self) -> Dict:
        """Get comprehensive status of all notification services."""
        return {
            "local_voice": voice_alarm.get_system_status(),
            "twilio_voice": twilio_voice.get_service_status(),
            "email": email_service.get_service_status(),
            "timestamp": datetime.now().isoformat()
        }


# Global instance
enhanced_reminder = EnhancedReminderService()
