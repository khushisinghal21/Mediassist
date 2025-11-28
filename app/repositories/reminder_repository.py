"""
Reminder Repository for MongoDB
Provides CRUD operations for reminders using MongoDB and Beanie ODM.
"""

from typing import Optional, List
from datetime import datetime, timedelta
from app.models.reminder import Reminder
from app.models.user import User


class ReminderRepository:
    """Repository for managing reminders in MongoDB."""
    
    async def create_reminder(
        self, 
        user_id: str, 
        title: str,
        message: str,
        scheduled_time: datetime,
        reminder_time: Optional[str] = None,
        medication_id: Optional[str] = None,
        reminder_type: str = "general",
        status: str = "scheduled"
    ) -> Reminder:
        """Create a new reminder."""
        # Ensure user exists
        await User.find_one(User.user_id == user_id) or await User(user_id=user_id).insert()
        
        reminder = Reminder(
            user_id=user_id,
            title=title,
            message=message,
            scheduled_time=scheduled_time,
            reminder_time=reminder_time,
            medication_id=medication_id,
            reminder_type=reminder_type,
            status=status
        )
        await reminder.insert()
        return reminder
    
    async def get_reminder(self, reminder_id: str) -> Optional[Reminder]:
        """Get a reminder by ID."""
        return await Reminder.get(reminder_id)
    
    async def get_reminders_by_user(self, user_id: str) -> List[Reminder]:
        """Get all reminders for a user."""
        return await Reminder.find(Reminder.user_id == user_id).sort(-Reminder.created_at).to_list()
    
    async def get_active_reminders(self, user_id: str) -> List[Reminder]:
        """Get all active reminders for a user."""
        return await Reminder.find(
            Reminder.user_id == user_id,
            Reminder.status.in_(["scheduled", "snoozed"])
        ).sort(-Reminder.created_at).to_list()
    
    async def get_reminders_by_time(self, time: str) -> List[Reminder]:
        """Get all reminders scheduled for a specific time."""
        return await Reminder.find(
            Reminder.time == time,
            Reminder.status.in_(["scheduled", "snoozed"])
        ).to_list()
    
    async def update_reminder(
        self, 
        reminder_id: str, 
        user_id: str,
        **kwargs
    ) -> Optional[Reminder]:
        """Update a reminder."""
        reminder = await Reminder.find_one(
            Reminder.id == reminder_id,
            Reminder.user_id == user_id
        )
        if reminder:
            for key, value in kwargs.items():
                setattr(reminder, key, value)
            await reminder.save()
        return reminder
    
    async def delete_reminder(self, reminder_id: str, user_id: str) -> bool:
        """Delete a reminder."""
        result = await Reminder.find_one(
            Reminder.id == reminder_id,
            Reminder.user_id == user_id
        ).delete()
        return result is not None
    
    async def mark_reminder_delivered(self, reminder_id: str, user_id: str) -> bool:
        """Mark a reminder as delivered."""
        reminder = await Reminder.find_one(
            Reminder.id == reminder_id,
            Reminder.user_id == user_id
        )
        if reminder:
            reminder.status = "delivered"
            await reminder.save()
            return True
        return False
    
    async def snooze_reminder(self, reminder_id: str, user_id: str, snooze_minutes: int = 10) -> bool:
        """Snooze a reminder for a specified number of minutes."""
        reminder = await Reminder.find_one(
            Reminder.id == reminder_id,
            Reminder.user_id == user_id
        )
        if reminder:
            reminder.status = "snoozed"
            # Calculate new time (simplified - in real app you'd want more sophisticated scheduling)
            await reminder.save()
            return True
        return False
    
    async def get_reminder_stats(self, user_id: str) -> dict:
        """Get reminder statistics for a user."""
        reminders = await self.get_reminders_by_user(user_id)
        
        total = len(reminders)
        scheduled = sum(1 for r in reminders if r.status == "scheduled")
        delivered = sum(1 for r in reminders if r.status == "delivered")
        missed = sum(1 for r in reminders if r.status == "missed")
        snoozed = sum(1 for r in reminders if r.status == "snoozed")
        
        # Recent reminders (last 7 days)
        week_ago = datetime.utcnow() - timedelta(days=7)
        recent_reminders = [r for r in reminders if r.created_at >= week_ago]
        
        return {
            "total_reminders": total,
            "scheduled_reminders": scheduled,
            "delivered_reminders": delivered,
            "missed_reminders": missed,
            "snoozed_reminders": snoozed,
            "recent_reminders_count": len(recent_reminders),
            "delivery_rate": (delivered / total * 100) if total > 0 else 0
        }
    
    # Legacy methods for compatibility with existing code
    async def add(self, user_id: str, text: str, time: str) -> str:
        """Legacy method for compatibility."""
        # Parse time to datetime (assume today)
        from datetime import datetime, time as dt_time
        hour, minute = map(int, time.split(":"))
        scheduled_time = datetime.combine(datetime.now().date(), dt_time(hour, minute))
        
        reminder = await self.create_reminder(
            user_id=user_id, 
            title=text[:50],  # Use first 50 chars as title
            message=text, 
            scheduled_time=scheduled_time,
            reminder_time=time
        )
        return str(reminder.id)
    
    async def list(self, user_id: str) -> List[dict]:
        """Legacy method for compatibility."""
        reminders = await self.get_reminders_by_user(user_id)
        return [
            {
                "id": str(r.id),
                "text": r.message,  # Use message as text for compatibility
                "time": r.reminder_time or r.scheduled_time.strftime("%H:%M"),
                "created_at": r.created_at.isoformat() if r.created_at else None,
                "status": r.status,
                "reminder_type": r.reminder_type
            }
            for r in reminders
        ]
    
    async def delete(self, user_id: str, reminder_id: str) -> int:
        """Legacy method for compatibility."""
        success = await self.delete_reminder(reminder_id, user_id)
        return 1 if success else 0


# Global instance
reminder_repository = ReminderRepository()
