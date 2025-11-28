from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.repositories.reminder_repository import reminder_repository
from app.services.reminder_agent import ReminderAgent

router = APIRouter(prefix="/reminders", tags=["reminders"])
reminder_agent = ReminderAgent()


class NewReminder(BaseModel):
    user_id: str
    text: str
    time: str


class ContactInfo(BaseModel):
    user_id: str
    phone_number: str | None = None
    email_address: str | None = None


@router.post("")
async def create_reminder(payload: NewReminder):
    rid = await reminder_repository.add(user_id=payload.user_id, text=payload.text, time=payload.time)
    return {"id": rid}


@router.get("/{user_id}")
async def list_reminders(user_id: str):
    return await reminder_repository.list(user_id)


@router.delete("/{user_id}/{reminder_id}")
async def delete_reminder(user_id: str, reminder_id: str):
    deleted = await reminder_repository.delete(user_id, reminder_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Reminder not found")
    return {"deleted": deleted}


@router.post("/set-contact")
async def set_user_contact_info(payload: ContactInfo):
    """Set user contact information for voice and email notifications."""
    result = reminder_agent.set_user_contact_info(
        user_id=payload.user_id,
        phone_number=payload.phone_number,
        email_address=payload.email_address
    )
    return {"message": result, "user_id": payload.user_id}


@router.post("/test/{user_id}")
async def test_reminder(user_id: str):
    """Send a test reminder to verify all notification systems."""
    result = await reminder_agent.send_test_reminder(user_id)
    return {"message": result}


@router.get("/status/{user_id}")
async def get_notification_status(user_id: str):
    """Get the status of all notification services for a user."""
    status = reminder_agent.get_notification_status(user_id)
    return status


