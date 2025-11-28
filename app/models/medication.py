"""
Medication Model for MediAssist MongoDB
"""

from beanie import Document, Indexed
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class MedicationFrequency(str, Enum):
    """Medication frequency options."""
    ONCE_DAILY = "once_daily"
    TWICE_DAILY = "twice_daily"
    THREE_TIMES_DAILY = "three_times_daily"
    FOUR_TIMES_DAILY = "four_times_daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    AS_NEEDED = "as_needed"
    CUSTOM = "custom"


class MedicationStatus(str, Enum):
    """Medication status."""
    ACTIVE = "active"
    INACTIVE = "inactive"
    COMPLETED = "completed"
    DISCONTINUED = "discontinued"


class MedicationDosage(BaseModel):
    """Medication dosage information."""
    amount: float = Field(..., description="Dosage amount")
    unit: str = Field(..., description="Unit of measurement (mg, ml, etc.)")
    form: Optional[str] = Field(None, description="Form (tablet, capsule, liquid, etc.)")


class MedicationSchedule(BaseModel):
    """Medication schedule information."""
    frequency: MedicationFrequency = Field(..., description="How often to take medication")
    times: List[str] = Field(default_factory=list, description="Specific times to take medication (HH:MM format)")
    days_of_week: List[int] = Field(default_factory=list, description="Days of week (0=Sunday, 1=Monday, etc.)")
    custom_schedule: Optional[Dict[str, Any]] = Field(None, description="Custom schedule details")


class MedicationSideEffects(BaseModel):
    """Medication side effects information."""
    common: List[str] = Field(default_factory=list, description="Common side effects")
    serious: List[str] = Field(default_factory=list, description="Serious side effects to watch for")
    user_reported: List[str] = Field(default_factory=list, description="User-reported side effects")


class Medication(Document):
    """Medication document model for MongoDB."""
    
    # Basic medication information
    user_id: Indexed(str) = Field(..., description="User who takes this medication")
    name: str = Field(..., description="Medication name")
    generic_name: Optional[str] = Field(None, description="Generic name of the medication")
    brand_name: Optional[str] = Field(None, description="Brand name of the medication")
    
    # Dosage information
    dosage: MedicationDosage = Field(..., description="Medication dosage")
    
    # Schedule information
    schedule: MedicationSchedule = Field(..., description="Medication schedule")
    
    # Medical information
    prescribed_for: Optional[str] = Field(None, description="Condition this medication is prescribed for")
    doctor_name: Optional[str] = Field(None, description="Doctor who prescribed this medication")
    pharmacy: Optional[str] = Field(None, description="Pharmacy where medication was obtained")
    
    # Status and dates
    status: MedicationStatus = Field(default=MedicationStatus.ACTIVE, description="Current status of medication")
    start_date: datetime = Field(default_factory=datetime.utcnow, description="When medication was started")
    end_date: Optional[datetime] = Field(None, description="When medication should be stopped")
    
    # Instructions and notes
    instructions: Optional[str] = Field(None, description="Special instructions for taking medication")
    notes: Optional[str] = Field(None, description="User notes about the medication")
    side_effects: MedicationSideEffects = Field(default_factory=MedicationSideEffects)
    
    # System fields
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    # Tracking information
    reminder_enabled: bool = Field(default=True, description="Whether reminders are enabled for this medication")
    last_taken: Optional[datetime] = Field(None, description="Last time medication was taken")
    adherence_rate: Optional[float] = Field(None, description="Medication adherence rate (0-1)")
    
    # Source information
    source_prescription_id: Optional[str] = Field(None, description="ID of prescription this medication came from")
    
    class Settings:
        name = "medications"
        indexes = [
            "user_id",
            "name",
            "status",
            "start_date",
            "reminder_enabled",
            [("user_id", 1), ("status", 1)],  # Compound index for user's active medications
            [("user_id", 1), ("name", 1)]     # Compound index for user's medications by name
        ]

    def update_timestamp(self):
        """Update the updated_at timestamp."""
        self.updated_at = datetime.utcnow()

    @classmethod
    async def find_by_user_id(cls, user_id: str) -> List["Medication"]:
        """Find all medications for a user."""
        return await cls.find(cls.user_id == user_id).sort("-created_at").to_list()

    @classmethod
    async def find_active_by_user_id(cls, user_id: str) -> List["Medication"]:
        """Find active medications for a user."""
        return await cls.find(
            cls.user_id == user_id,
            cls.status == MedicationStatus.ACTIVE
        ).sort("-created_at").to_list()

    @classmethod
    async def find_by_name(cls, user_id: str, name: str) -> List["Medication"]:
        """Find medications by name for a user."""
        return await cls.find(
            cls.user_id == user_id,
            cls.name == name
        ).to_list()

    @classmethod
    async def find_by_prescription_id(cls, prescription_id: str) -> List["Medication"]:
        """Find medications created from a specific prescription."""
        return await cls.find(cls.source_prescription_id == prescription_id).to_list()

    @classmethod
    async def get_user_medication_stats(cls, user_id: str) -> Dict[str, Any]:
        """Get medication statistics for a user."""
        pipeline = [
            {"$match": {"user_id": user_id}},
            {
                "$group": {
                    "_id": "$status",
                    "count": {"$sum": 1},
                    "avg_adherence": {"$avg": "$adherence_rate"}
                }
            }
        ]
        
        results = await cls.aggregate(pipeline).to_list()
        stats = {
            "total_medications": 0,
            "active_medications": 0,
            "inactive_medications": 0,
            "completed_medications": 0,
            "average_adherence": 0.0
        }
        
        total_adherence = 0
        total_with_adherence = 0
        
        for result in results:
            status = result["_id"]
            count = result["count"]
            adherence = result.get("avg_adherence", 0)
            
            stats["total_medications"] += count
            
            if status == MedicationStatus.ACTIVE:
                stats["active_medications"] = count
            elif status == MedicationStatus.INACTIVE:
                stats["inactive_medications"] = count
            elif status == MedicationStatus.COMPLETED:
                stats["completed_medications"] = count
            
            if adherence:
                total_adherence += adherence * count
                total_with_adherence += count
        
        if total_with_adherence > 0:
            stats["average_adherence"] = total_adherence / total_with_adherence
        
        return stats

    async def mark_as_taken(self, taken_time: Optional[datetime] = None):
        """Mark medication as taken at a specific time."""
        self.last_taken = taken_time or datetime.utcnow()
        self.update_timestamp()
        await self.save()

    async def update_status(self, status: MedicationStatus):
        """Update medication status."""
        self.status = status
        if status == MedicationStatus.COMPLETED:
            self.end_date = datetime.utcnow()
        self.update_timestamp()
        await self.save()

    async def update_adherence_rate(self, rate: float):
        """Update medication adherence rate."""
        self.adherence_rate = max(0.0, min(1.0, rate))  # Clamp between 0 and 1
        self.update_timestamp()
        await self.save()

    async def add_side_effect(self, side_effect: str, is_serious: bool = False):
        """Add a side effect to the medication."""
        if is_serious:
            if side_effect not in self.side_effects.serious:
                self.side_effects.serious.append(side_effect)
        else:
            if side_effect not in self.side_effects.user_reported:
                self.side_effects.user_reported.append(side_effect)
        
        self.update_timestamp()
        await self.save()

    async def update_instructions(self, instructions: str):
        """Update medication instructions."""
        self.instructions = instructions
        self.update_timestamp()
        await self.save()

    async def toggle_reminders(self, enabled: bool):
        """Toggle reminder notifications for this medication."""
        self.reminder_enabled = enabled
        self.update_timestamp()
        await self.save()

    def is_due_now(self) -> bool:
        """Check if medication is due now based on schedule."""
        if not self.reminder_enabled or self.status != MedicationStatus.ACTIVE:
            return False
        
        now = datetime.utcnow()
        current_time = now.strftime("%H:%M")
        current_day = now.weekday()  # 0 = Monday, 6 = Sunday
        
        # Check if current time matches any scheduled times
        if current_time in self.schedule.times:
            # If no specific days are set, assume daily
            if not self.schedule.days_of_week:
                return True
            
            # Check if current day is in the schedule
            # Convert weekday to match our format (0=Sunday)
            adjusted_day = (current_day + 1) % 7
            return adjusted_day in self.schedule.days_of_week
        
        return False

    def get_next_due_time(self) -> Optional[str]:
        """Get the next due time for this medication."""
        if not self.schedule.times:
            return None
        
        now = datetime.utcnow()
        current_time = now.strftime("%H:%M")
        
        # Find next scheduled time
        for time in sorted(self.schedule.times):
            if time > current_time:
                return time
        
        # If no time is later today, return the first time tomorrow
        return self.schedule.times[0]

    def to_dict(self) -> Dict[str, Any]:
        """Convert medication to dictionary."""
        return {
            "id": str(self.id),
            "user_id": self.user_id,
            "name": self.name,
            "generic_name": self.generic_name,
            "brand_name": self.brand_name,
            "dosage": self.dosage.dict(),
            "schedule": self.schedule.dict(),
            "prescribed_for": self.prescribed_for,
            "doctor_name": self.doctor_name,
            "pharmacy": self.pharmacy,
            "status": self.status,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "instructions": self.instructions,
            "notes": self.notes,
            "side_effects": self.side_effects.dict(),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "reminder_enabled": self.reminder_enabled,
            "last_taken": self.last_taken,
            "adherence_rate": self.adherence_rate,
            "source_prescription_id": self.source_prescription_id
        }

    def to_api_response(self) -> Dict[str, Any]:
        """Convert to API response format."""
        return {
            "medication_id": str(self.id),
            "name": self.name,
            "generic_name": self.generic_name,
            "brand_name": self.brand_name,
            "dosage": f"{self.dosage.amount} {self.dosage.unit}",
            "frequency": self.schedule.frequency,
            "times": self.schedule.times,
            "prescribed_for": self.prescribed_for,
            "doctor_name": self.doctor_name,
            "status": self.status,
            "instructions": self.instructions,
            "reminder_enabled": self.reminder_enabled,
            "last_taken": self.last_taken.isoformat() if self.last_taken else None,
            "adherence_rate": self.adherence_rate,
            "is_due_now": self.is_due_now(),
            "next_due_time": self.get_next_due_time()
        }
