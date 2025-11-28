"""
User Model for MediAssist MongoDB
"""

from beanie import Document, Indexed
from pydantic import BaseModel, Field, EmailStr
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class NotificationPreferences(BaseModel):
    """User notification preferences."""
    enable_local_voice: bool = True
    enable_twilio_calls: bool = False
    enable_email: bool = False
    phone_number: Optional[str] = None
    email_address: Optional[EmailStr] = None


class UserProfile(BaseModel):
    """User profile information."""
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    date_of_birth: Optional[datetime] = None
    emergency_contact: Optional[str] = None
    medical_conditions: List[str] = Field(default_factory=list)
    allergies: List[str] = Field(default_factory=list)
    current_medications: List[str] = Field(default_factory=list)


class User(Document):
    """User document model for MongoDB."""
    
    # Basic user information
    user_id: Indexed(str, unique=True) = Field(..., description="Unique user identifier")
    username: Optional[str] = Field(None, description="Username for login")
    email: Optional[EmailStr] = Field(None, description="User email address")
    password_hash: Optional[str] = Field(None, description="Hashed password for authentication")
    
    # Profile information
    profile: UserProfile = Field(default_factory=UserProfile)
    
    # Notification preferences
    notifications: NotificationPreferences = Field(default_factory=NotificationPreferences)
    
    # System fields
    is_active: bool = Field(default=True, description="Whether user account is active")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    last_login: Optional[datetime] = None
    last_activity: Optional[datetime] = Field(default_factory=datetime.utcnow, description="Last user activity timestamp")
    last_check_in: Optional[datetime] = Field(None, description="Last check-in message sent timestamp")
    pending_check_in: bool = Field(default=False, description="Whether a check-in is pending response")
    
    # Preferences and settings
    language: str = Field(default="en", description="User's preferred language")
    timezone: str = Field(default="UTC", description="User's timezone")
    
    # Health and medication tracking
    health_metrics: Dict[str, Any] = Field(default_factory=dict, description="Health tracking data")
    medication_schedule: Dict[str, Any] = Field(default_factory=dict, description="Medication schedule preferences")
    
    class Settings:
        name = "users"
        indexes = [
            "user_id",
            "email",
            "created_at",
            "is_active"
        ]

    def update_timestamp(self):
        """Update the updated_at timestamp."""
        self.updated_at = datetime.utcnow()

    @classmethod
    async def find_by_user_id(cls, user_id: str) -> Optional["User"]:
        """Find user by user_id."""
        return await cls.find_one(cls.user_id == user_id)

    @classmethod
    async def find_active_users(cls) -> List["User"]:
        """Find all active users."""
        return await cls.find(cls.is_active == True).to_list()

    async def update_notification_preferences(
        self,
        phone_number: Optional[str] = None,
        email_address: Optional[EmailStr] = None,
        enable_local_voice: bool = True,
        enable_twilio_calls: bool = False,
        enable_email: bool = False
    ):
        """Update user notification preferences."""
        self.notifications.phone_number = phone_number
        self.notifications.email_address = email_address
        self.notifications.enable_local_voice = enable_local_voice
        self.notifications.enable_twilio_calls = enable_twilio_calls
        self.notifications.enable_email = enable_email
        self.update_timestamp()
        await self.save()

    async def add_medical_condition(self, condition: str):
        """Add a medical condition to user profile."""
        if condition not in self.profile.medical_conditions:
            self.profile.medical_conditions.append(condition)
            self.update_timestamp()
            await self.save()

    async def add_allergy(self, allergy: str):
        """Add an allergy to user profile."""
        if allergy not in self.profile.allergies:
            self.profile.allergies.append(allergy)
            self.update_timestamp()
            await self.save()

    async def add_current_medication(self, medication: str):
        """Add a current medication to user profile."""
        if medication not in self.profile.current_medications:
            self.profile.current_medications.append(medication)
            self.update_timestamp()
            await self.save()

    async def update_health_metric(self, metric_name: str, value: Any):
        """Update a health metric."""
        self.health_metrics[metric_name] = {
            "value": value,
            "timestamp": datetime.utcnow()
        }
        self.update_timestamp()
        await self.save()

    def get_full_name(self) -> str:
        """Get user's full name."""
        if self.profile.first_name and self.profile.last_name:
            return f"{self.profile.first_name} {self.profile.last_name}"
        elif self.profile.first_name:
            return self.profile.first_name
        elif self.username:
            return self.username
        else:
            return self.user_id

    def to_dict(self) -> Dict[str, Any]:
        """Convert user to dictionary."""
        return {
            "user_id": self.user_id,
            "username": self.username,
            "email": self.email,
            "profile": self.profile.dict(),
            "notifications": self.notifications.dict(),
            "is_active": self.is_active,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "last_login": self.last_login,
            "language": self.language,
            "timezone": self.timezone,
            "health_metrics": self.health_metrics,
            "medication_schedule": self.medication_schedule
        }
