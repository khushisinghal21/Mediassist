"""
Reminder Model for MediAssist MongoDB
"""

from beanie import Document, Indexed
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime, time
from enum import Enum


class ReminderType(str, Enum):
    """Types of reminders."""
    MEDICATION = "medication"
    APPOINTMENT = "appointment"
    CHECKUP = "checkup"
    EXERCISE = "exercise"
    MEAL = "meal"
    GENERAL = "general"


class ReminderStatus(str, Enum):
    """Reminder status."""
    SCHEDULED = "scheduled"
    DELIVERED = "delivered"
    MISSED = "missed"
    SNOOZED = "snoozed"
    CANCELLED = "cancelled"
    COMPLETED = "completed"


class ReminderPriority(str, Enum):
    """Reminder priority levels."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class ReminderFrequency(BaseModel):
    """Reminder frequency configuration."""
    type: str = Field(default="daily", description="Frequency type: daily, weekly, monthly, custom")
    interval: int = Field(default=1, description="Interval between reminders")
    days_of_week: List[int] = Field(default_factory=list, description="Days of week (0=Sunday, 1=Monday, etc.)")
    end_date: Optional[datetime] = Field(None, description="When to stop repeating")


class Reminder(Document):
    """Reminder document model for MongoDB."""
    
    # Basic reminder information
    user_id: Indexed(str) = Field(..., description="User who owns this reminder")
    title: str = Field(..., description="Reminder title")
    message: str = Field(..., description="Reminder message content")
    reminder_type: ReminderType = Field(default=ReminderType.GENERAL, description="Type of reminder")
    
    # Scheduling information
    scheduled_time: datetime = Field(..., description="When the reminder should be delivered")
    reminder_time: Optional[str] = Field(None, description="Time of day in HH:MM format")
    frequency: Optional[ReminderFrequency] = Field(None, description="Repeat frequency configuration")
    
    # Status and priority
    status: ReminderStatus = Field(default=ReminderStatus.SCHEDULED, description="Current status of reminder")
    priority: ReminderPriority = Field(default=ReminderPriority.MEDIUM, description="Reminder priority")
    
    # Related entities
    medication_id: Optional[str] = Field(None, description="Related medication ID if applicable")
    prescription_id: Optional[str] = Field(None, description="Related prescription ID if applicable")
    
    # Notification preferences
    notification_methods: List[str] = Field(
        default_factory=lambda: ["local_voice"], 
        description="Notification methods: local_voice, twilio_call, email, push"
    )
    
    # Tracking information
    delivery_attempts: int = Field(default=0, description="Number of delivery attempts")
    last_delivery_attempt: Optional[datetime] = Field(None, description="Last delivery attempt timestamp")
    snooze_count: int = Field(default=0, description="Number of times reminder was snoozed")
    snooze_until: Optional[datetime] = Field(None, description="When snooze expires")
    
    # User interaction
    user_acknowledged: bool = Field(default=False, description="Whether user acknowledged the reminder")
    user_response: Optional[str] = Field(None, description="User's response to the reminder")
    completion_notes: Optional[str] = Field(None, description="Notes about reminder completion")
    
    # System fields
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    created_by: str = Field(default="system", description="Who created the reminder")
    
    # Additional data
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional reminder metadata")
    tags: List[str] = Field(default_factory=list, description="Tags for categorization")
    
    class Settings:
        name = "reminders"
        indexes = [
            "user_id",
            "scheduled_time",
            "status",
            "reminder_type",
            "priority",
            "medication_id",
            [("user_id", 1), ("status", 1)],  # Compound index for user's active reminders
            [("user_id", 1), ("scheduled_time", 1)],  # Compound index for user's scheduled reminders
            [("status", 1), ("scheduled_time", 1)]  # Compound index for due reminders
        ]

    def update_timestamp(self):
        """Update the updated_at timestamp."""
        self.updated_at = datetime.utcnow()

    @classmethod
    async def find_by_user_id(cls, user_id: str) -> List["Reminder"]:
        """Find all reminders for a user, ordered by scheduled time."""
        return await cls.find(cls.user_id == user_id).sort("scheduled_time").to_list()

    @classmethod
    async def find_active_by_user_id(cls, user_id: str) -> List["Reminder"]:
        """Find active reminders for a user."""
        return await cls.find(
            cls.user_id == user_id,
            cls.status.in_([ReminderStatus.SCHEDULED, ReminderStatus.SNOOZED])
        ).sort("scheduled_time").to_list()

    @classmethod
    async def find_due_reminders(cls, current_time: Optional[datetime] = None) -> List["Reminder"]:
        """Find reminders that are due for delivery."""
        if current_time is None:
            current_time = datetime.utcnow()
        
        return await cls.find(
            cls.status == ReminderStatus.SCHEDULED,
            cls.scheduled_time <= current_time,
            cls.snooze_until <= current_time
        ).to_list()

    @classmethod
    async def find_by_medication_id(cls, medication_id: str) -> List["Reminder"]:
        """Find reminders related to a specific medication."""
        return await cls.find(cls.medication_id == medication_id).to_list()

    @classmethod
    async def find_by_type(cls, user_id: str, reminder_type: ReminderType) -> List["Reminder"]:
        """Find reminders by type for a user."""
        return await cls.find(
            cls.user_id == user_id,
            cls.reminder_type == reminder_type
        ).sort("scheduled_time").to_list()

    @classmethod
    async def get_user_reminder_stats(cls, user_id: str) -> Dict[str, Any]:
        """Get reminder statistics for a user."""
        pipeline = [
            {"$match": {"user_id": user_id}},
            {
                "$group": {
                    "_id": "$status",
                    "count": {"$sum": 1},
                    "avg_delivery_attempts": {"$avg": "$delivery_attempts"}
                }
            }
        ]
        
        results = await cls.aggregate(pipeline).to_list()
        stats = {
            "total_reminders": 0,
            "scheduled_reminders": 0,
            "delivered_reminders": 0,
            "missed_reminders": 0,
            "completed_reminders": 0,
            "average_delivery_attempts": 0
        }
        
        total_attempts = 0
        total_reminders = 0
        
        for result in results:
            status = result["_id"]
            count = result["count"]
            avg_attempts = result.get("avg_delivery_attempts", 0)
            
            stats["total_reminders"] += count
            total_attempts += avg_attempts * count
            total_reminders += count
            
            if status == ReminderStatus.SCHEDULED:
                stats["scheduled_reminders"] = count
            elif status == ReminderStatus.DELIVERED:
                stats["delivered_reminders"] = count
            elif status == ReminderStatus.MISSED:
                stats["missed_reminders"] = count
            elif status == ReminderStatus.COMPLETED:
                stats["completed_reminders"] = count
        
        if total_reminders > 0:
            stats["average_delivery_attempts"] = total_attempts / total_reminders
        
        return stats

    async def mark_as_delivered(self, delivery_time: Optional[datetime] = None):
        """Mark reminder as delivered."""
        self.status = ReminderStatus.DELIVERED
        self.delivery_attempts += 1
        self.last_delivery_attempt = delivery_time or datetime.utcnow()
        self.update_timestamp()
        await self.save()

    async def mark_as_missed(self):
        """Mark reminder as missed."""
        self.status = ReminderStatus.MISSED
        self.delivery_attempts += 1
        self.last_delivery_attempt = datetime.utcnow()
        self.update_timestamp()
        await self.save()

    async def snooze(self, snooze_until: datetime):
        """Snooze the reminder until a specific time."""
        self.status = ReminderStatus.SNOOZED
        self.snooze_count += 1
        self.snooze_until = snooze_until
        self.update_timestamp()
        await self.save()

    async def acknowledge(self, user_response: Optional[str] = None):
        """Mark reminder as acknowledged by user."""
        self.user_acknowledged = True
        self.user_response = user_response
        self.update_timestamp()
        await self.save()

    async def complete(self, completion_notes: Optional[str] = None):
        """Mark reminder as completed."""
        self.status = ReminderStatus.COMPLETED
        self.completion_notes = completion_notes
        self.user_acknowledged = True
        self.update_timestamp()
        await self.save()

    async def cancel(self):
        """Cancel the reminder."""
        self.status = ReminderStatus.CANCELLED
        self.update_timestamp()
        await self.save()

    async def reschedule(self, new_time: datetime):
        """Reschedule the reminder to a new time."""
        self.scheduled_time = new_time
        self.status = ReminderStatus.SCHEDULED
        self.snooze_until = None
        self.update_timestamp()
        await self.save()

    async def add_tag(self, tag: str):
        """Add a tag to the reminder."""
        if tag not in self.tags:
            self.tags.append(tag)
            self.update_timestamp()
            await self.save()

    async def update_priority(self, priority: ReminderPriority):
        """Update reminder priority."""
        self.priority = priority
        self.update_timestamp()
        await self.save()

    def is_overdue(self) -> bool:
        """Check if reminder is overdue."""
        if self.status != ReminderStatus.SCHEDULED:
            return False
        
        now = datetime.utcnow()
        return self.scheduled_time < now and (
            self.snooze_until is None or self.snooze_until < now
        )

    def get_time_until_due(self) -> Optional[int]:
        """Get seconds until reminder is due."""
        if self.status != ReminderStatus.SCHEDULED:
            return None
        
        now = datetime.utcnow()
        due_time = self.snooze_until if self.snooze_until else self.scheduled_time
        
        if due_time > now:
            return int((due_time - now).total_seconds())
        
        return 0

    def should_be_delivered(self) -> bool:
        """Check if reminder should be delivered now."""
        if self.status != ReminderStatus.SCHEDULED:
            return False
        
        now = datetime.utcnow()
        
        # Check if it's time to deliver
        if self.scheduled_time > now:
            return False
        
        # Check if snooze period has expired
        if self.snooze_until and self.snooze_until > now:
            return False
        
        return True

    def to_dict(self) -> Dict[str, Any]:
        """Convert reminder to dictionary."""
        return {
            "id": str(self.id),
            "user_id": self.user_id,
            "title": self.title,
            "message": self.message,
            "reminder_type": self.reminder_type,
            "scheduled_time": self.scheduled_time,
            "reminder_time": self.reminder_time,
            "frequency": self.frequency.dict() if self.frequency else None,
            "status": self.status,
            "priority": self.priority,
            "medication_id": self.medication_id,
            "prescription_id": self.prescription_id,
            "notification_methods": self.notification_methods,
            "delivery_attempts": self.delivery_attempts,
            "last_delivery_attempt": self.last_delivery_attempt,
            "snooze_count": self.snooze_count,
            "snooze_until": self.snooze_until,
            "user_acknowledged": self.user_acknowledged,
            "user_response": self.user_response,
            "completion_notes": self.completion_notes,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "created_by": self.created_by,
            "metadata": self.metadata,
            "tags": self.tags
        }

    def to_api_response(self) -> Dict[str, Any]:
        """Convert to API response format."""
        return {
            "reminder_id": str(self.id),
            "title": self.title,
            "message": self.message,
            "type": self.reminder_type,
            "scheduled_time": self.scheduled_time.isoformat(),
            "status": self.status,
            "priority": self.priority,
            "medication_id": self.medication_id,
            "notification_methods": self.notification_methods,
            "is_overdue": self.is_overdue(),
            "time_until_due": self.get_time_until_due(),
            "should_be_delivered": self.should_be_delivered(),
            "created_at": self.created_at.isoformat(),
            "tags": self.tags
        }
