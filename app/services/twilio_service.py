"""
Twilio Voice Service for MediAssist
Provides voice call functionality for medication reminders using Twilio.
"""

import os
from typing import Optional
from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse
from app.config import get_settings


class TwilioVoiceService:
    """Service for making voice calls using Twilio for medication reminders."""
    
    def __init__(self):
        self.settings = get_settings()
        self.client = None
        self._initialize_client()
    
    def _initialize_client(self):
        """Initialize the Twilio client."""
        if not self.settings.twilio_account_sid or not self.settings.twilio_auth_token:
            print("[TwilioVoice] Twilio credentials not configured. Voice calls will be disabled.")
            return
        
        try:
            self.client = Client(
                self.settings.twilio_account_sid,
                self.settings.twilio_auth_token
            )
            print("[TwilioVoice] Twilio client initialized successfully")
        except Exception as e:
            print(f"[TwilioVoice] Failed to initialize Twilio client: {e}")
            self.client = None
    
    def is_available(self) -> bool:
        """Check if Twilio service is available."""
        return (
            self.client is not None and
            self.settings.twilio_phone_number is not None
        )
    
    def generate_twiml_response(self, message: str) -> str:
        """Generate TwiML response for voice call."""
        response = VoiceResponse()
        
        # Say the message with slow speech for elderly users
        response.say(
            message,
            voice='alice',  # Clear, friendly voice
            language='en-US',
            slow=True  # Slower speech for better comprehension
        )
        
        # Add a pause
        response.pause(length=2)
        
        # Repeat the message once more
        response.say(
            f"Remember: {message}",
            voice='alice',
            language='en-US',
            slow=True
        )
        
        # Add another pause
        response.pause(length=2)
        
        # Thank the user
        response.say(
            "Thank you for using MediAssist. Have a great day!",
            voice='alice',
            language='en-US',
            slow=True
        )
        
        return str(response)
    
    def make_voice_call(self, to_phone: str, message: str) -> dict:
        """
        Make a voice call to the specified phone number.
        
        Args:
            to_phone: Phone number to call (in E.164 format, e.g., +1234567890)
            message: Message to speak during the call
            
        Returns:
            dict: Call result with success status and call SID if successful
        """
        if not self.is_available():
            return {
                "success": False,
                "error": "Twilio service not available or not configured",
                "call_sid": None
            }
        
        try:
            # Generate TwiML response
            twiml = self.generate_twiml_response(message)
            
            # Make the call
            call = self.client.calls.create(
                to=to_phone,
                from_=self.settings.twilio_phone_number,
                twiml=twiml,
                timeout=30  # 30 seconds timeout
            )
            
            print(f"[TwilioVoice] Voice call initiated successfully. Call SID: {call.sid}")
            
            return {
                "success": True,
                "call_sid": call.sid,
                "status": call.status,
                "error": None
            }
            
        except Exception as e:
            print(f"[TwilioVoice] Failed to make voice call: {e}")
            return {
                "success": False,
                "error": str(e),
                "call_sid": None
            }
    
    def get_call_status(self, call_sid: str) -> dict:
        """Get the status of a specific call."""
        if not self.client:
            return {
                "success": False,
                "error": "Twilio client not available",
                "status": None
            }
        
        try:
            call = self.client.calls(call_sid).fetch()
            return {
                "success": True,
                "status": call.status,
                "duration": call.duration,
                "price": call.price,
                "error": None
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "status": None
            }
    
    def format_phone_number(self, phone_number: str) -> str:
        """Format phone number to E.164 format."""
        # Remove all non-digit characters
        digits = ''.join(filter(str.isdigit, phone_number))
        
        # If it starts with 1 and is 11 digits, it's already formatted
        if len(digits) == 11 and digits.startswith('1'):
            return f"+{digits}"
        
        # If it's 10 digits, assume US number and add +1
        if len(digits) == 10:
            return f"+1{digits}"
        
        # If it already starts with +, return as is
        if phone_number.startswith('+'):
            return phone_number
        
        # Otherwise, add + and return
        return f"+{digits}"
    
    def test_voice_call(self, to_phone: str) -> dict:
        """Test the voice call system with a simple message."""
        test_message = "Hello! This is a test call from MediAssist. Your voice reminder system is working correctly."
        return self.make_voice_call(to_phone, test_message)
    
    def get_service_status(self) -> dict:
        """Get the status of the Twilio voice service."""
        return {
            "available": self.is_available(),
            "client_initialized": self.client is not None,
            "phone_number_configured": self.settings.twilio_phone_number is not None,
            "account_sid_configured": self.settings.twilio_account_sid is not None,
            "auth_token_configured": self.settings.twilio_auth_token is not None,
            "twilio_phone_number": self.settings.twilio_phone_number
        }


# Global instance
twilio_voice = TwilioVoiceService()
