"""
Notification Router for MediAssist
Provides endpoints for managing Twilio voice calls and email notifications.
"""

from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel, EmailStr
from typing import Optional, List, Dict
import asyncio

from app.services.enhanced_reminder_service import enhanced_reminder
from app.services.twilio_service import twilio_voice
from app.services.email_service import email_service

router = APIRouter(prefix="/notifications", tags=["notifications"])


class UserContactInfo(BaseModel):
    user_id: str
    phone_number: Optional[str] = None
    email_address: Optional[EmailStr] = None
    enable_local_voice: bool = True
    enable_twilio_calls: bool = True
    enable_email: bool = True
    enable_sound_alarm: bool = True


class ReminderRequest(BaseModel):
    user_id: str
    reminder_text: str
    reminder_time: str
    user_name: Optional[str] = None


class BatchReminderRequest(BaseModel):
    reminders: List[ReminderRequest]


class TestRequest(BaseModel):
    user_id: str
    test_phone: Optional[str] = None
    test_email: Optional[EmailStr] = None


@router.post("/setup-user")
async def setup_user_notifications(contact_info: UserContactInfo):
    """Set up user notification preferences and contact information."""
    try:
        enhanced_reminder.set_user_preferences(
            user_id=contact_info.user_id,
            phone_number=contact_info.phone_number,
            email_address=contact_info.email_address,
            enable_local_voice=contact_info.enable_local_voice,
            enable_twilio_calls=contact_info.enable_twilio_calls,
            enable_email=contact_info.enable_email,
            enable_sound_alarm=contact_info.enable_sound_alarm
        )
        
        return {
            "success": True,
            "message": f"Notification preferences updated for user {contact_info.user_id}",
            "user_id": contact_info.user_id
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to setup user notifications: {str(e)}")


@router.post("/send-reminder")
async def send_reminder(reminder: ReminderRequest, background_tasks: BackgroundTasks):
    """Send a comprehensive reminder using all available notification methods."""
    try:
        # Run the reminder in the background to avoid blocking the API
        result = await enhanced_reminder.send_comprehensive_reminder(
            user_id=reminder.user_id,
            reminder_text=reminder.reminder_text,
            reminder_time=reminder.reminder_time,
            user_name=reminder.user_name
        )
        
        return {
            "success": result["overall_success"],
            "message": "Reminder sent successfully" if result["overall_success"] else "Some notification methods failed",
            "results": result
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to send reminder: {str(e)}")


@router.post("/send-batch-reminders")
async def send_batch_reminders(batch_request: BatchReminderRequest, background_tasks: BackgroundTasks):
    """Send reminders to multiple users."""
    try:
        reminders_data = []
        for reminder in batch_request.reminders:
            reminders_data.append({
                "user_id": reminder.user_id,
                "reminder_text": reminder.reminder_text,
                "reminder_time": reminder.reminder_time,
                "user_name": reminder.user_name
            })
        
        result = await enhanced_reminder.send_reminder_batch(reminders_data)
        
        return {
            "success": result["success_rate"] > 0,
            "message": f"Batch reminders processed: {result['successful_reminders']}/{result['total_reminders']} successful",
            "results": result
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to send batch reminders: {str(e)}")


@router.post("/test-services")
async def test_notification_services(test_request: TestRequest):
    """Test all notification services for a user."""
    try:
        result = enhanced_reminder.test_all_services(
            user_id=test_request.user_id,
            test_phone=test_request.test_phone,
            test_email=test_request.test_email
        )
        
        return {
            "success": result["overall_success"],
            "message": "Service test completed",
            "results": result
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to test services: {str(e)}")


@router.get("/status")
async def get_notification_status():
    """Get the status of all notification services."""
    try:
        status = enhanced_reminder.get_service_status()
        return {
            "success": True,
            "services": status
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get service status: {str(e)}")


@router.get("/status/{user_id}")
async def get_user_notification_status(user_id: str):
    """Get notification status and preferences for a specific user."""
    try:
        preferences = enhanced_reminder.get_user_preferences(user_id)
        service_status = enhanced_reminder.get_service_status()
        
        return {
            "success": True,
            "user_id": user_id,
            "preferences": preferences,
            "service_status": service_status
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get user status: {str(e)}")


@router.post("/twilio/call")
async def make_twilio_call(phone_number: str, message: str):
    """Make a direct Twilio voice call."""
    try:
        if not twilio_voice.is_available():
            raise HTTPException(status_code=503, detail="Twilio service not available")
        
        result = twilio_voice.make_voice_call(phone_number, message)
        
        return {
            "success": result["success"],
            "message": "Voice call initiated" if result["success"] else "Failed to initiate voice call",
            "call_sid": result.get("call_sid"),
            "error": result.get("error")
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to make voice call: {str(e)}")


@router.get("/twilio/call/{call_sid}/status")
async def get_twilio_call_status(call_sid: str):
    """Get the status of a specific Twilio call."""
    try:
        result = twilio_voice.get_call_status(call_sid)
        
        return {
            "success": result["success"],
            "call_sid": call_sid,
            "status": result.get("status"),
            "duration": result.get("duration"),
            "price": result.get("price"),
            "error": result.get("error")
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get call status: {str(e)}")


@router.post("/email/send")
async def send_email_notification(
    to_email: EmailStr, 
    reminder_text: str, 
    reminder_time: str, 
    user_name: Optional[str] = None
):
    """Send a direct email notification."""
    try:
        if not email_service.is_available():
            raise HTTPException(status_code=503, detail="Email service not available")
        
        result = email_service.send_reminder_email(
            to_email=to_email,
            reminder_message=reminder_text,
            reminder_time=reminder_time,
            user_name=user_name
        )
        
        return {
            "success": result["success"],
            "message": "Email sent successfully" if result["success"] else "Failed to send email",
            "message_id": result.get("message_id"),
            "error": result.get("error")
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to send email: {str(e)}")


@router.post("/email/test")
async def test_email_service(test_email: EmailStr):
    """Send a test email to verify the email service."""
    try:
        if not email_service.is_available():
            raise HTTPException(status_code=503, detail="Email service not available")
        
        result = email_service.send_test_email(str(test_email))
        
        return {
            "success": result["success"],
            "message": "Test email sent successfully" if result["success"] else "Failed to send test email",
            "message_id": result.get("message_id"),
            "error": result.get("error")
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to send test email: {str(e)}")


@router.post("/twilio/test")
async def test_twilio_service(test_phone: str):
    """Make a test Twilio call to verify the service."""
    try:
        if not twilio_voice.is_available():
            raise HTTPException(status_code=503, detail="Twilio service not available")
        
        result = twilio_voice.test_voice_call(test_phone)
        
        return {
            "success": result["success"],
            "message": "Test call initiated successfully" if result["success"] else "Failed to initiate test call",
            "call_sid": result.get("call_sid"),
            "error": result.get("error")
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to make test call: {str(e)}")
