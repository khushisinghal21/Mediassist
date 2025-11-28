"""
Medication Repository for MongoDB
Provides CRUD operations for medications using MongoDB and Beanie ODM.
"""

from typing import Optional, List
from datetime import datetime
from app.models.medication import (
    Medication,
    MedicationStatus,
    MedicationSideEffects,
    MedicationDosage,
    MedicationSchedule,
)
from app.models.user import User


class MedicationRepository:
    """Repository for managing medications in MongoDB."""
    
    async def create_medication(
        self,
        user_id: str,
        name: str,
        dosage: MedicationDosage,
        schedule: MedicationSchedule,
        side_effects: Optional["MedicationSideEffects"] = None,
        instructions: Optional[str] = None,
        interactions: Optional[str] = None,
        prescribed_for: Optional[str] = None,
        status: MedicationStatus = MedicationStatus.ACTIVE,
        source_prescription_id: Optional[str] = None
    ) -> Medication:
        """Create a new medication."""
        # Ensure user exists
        await User.find_one(User.user_id == user_id) or await User(user_id=user_id).insert()
        
        # Ensure side_effects is a valid object (model disallows None)
        se = side_effects if side_effects is not None else MedicationSideEffects()

        medication = Medication(
            user_id=user_id,
            name=name,
            dosage=dosage,
            schedule=schedule,
            side_effects=se,
            instructions=instructions or "",
            prescribed_for=prescribed_for,
            interactions=interactions or "",
            status=status,
            source_prescription_id=source_prescription_id
        )
        await medication.insert()
        return medication
    
    async def get_medication(self, medication_id: str) -> Optional[Medication]:
        """Get a medication by ID."""
        return await Medication.get(medication_id)
    
    async def get_medications_by_user(self, user_id: str, active_only: bool = True) -> List[Medication]:
        """Get all medications for a user."""
        query = Medication.find(Medication.user_id == user_id)
        if active_only:
            query = query.find(Medication.status == MedicationStatus.ACTIVE)
        return await query.sort(-Medication.created_at).to_list()
    
    async def update_medication(
        self,
        medication_id: str,
        user_id: str,
        **kwargs
    ) -> Optional[Medication]:
        """Update a medication."""
        medication = await Medication.find_one(
            Medication.id == medication_id,
            Medication.user_id == user_id
        )
        if medication:
            for key, value in kwargs.items():
                setattr(medication, key, value)
            await medication.save()
        return medication
    
    async def delete_medication(self, medication_id: str, user_id: str) -> bool:
        """Delete a medication."""
        result = await Medication.find_one(
            Medication.id == medication_id,
            Medication.user_id == user_id
        ).delete()
        return result is not None
    
    async def deactivate_medication(self, medication_id: str, user_id: str) -> bool:
        """Deactivate a medication (soft delete)."""
        medication = await Medication.find_one(
            Medication.id == medication_id,
            Medication.user_id == user_id
        )
        if medication:
            medication.status = MedicationStatus.INACTIVE
            await medication.save()
            return True
        return False
    
    async def get_medications_by_frequency(self, frequency: str) -> List[Medication]:
        """Get all active medications with a specific frequency."""
        return await Medication.find(
            Medication.schedule.frequency == frequency,
            Medication.status == MedicationStatus.ACTIVE
        ).to_list()
    
    async def get_medications_by_time(self, time: str) -> List[Medication]:
        """Get all active medications scheduled for a specific time."""
        return await Medication.find(
            Medication.schedule.times.in_([time]),
            Medication.status == MedicationStatus.ACTIVE
        ).to_list()
    
    async def search_medications(self, user_id: str, search_term: str) -> List[Medication]:
        """Search medications by name."""
        # Get all medications for user and filter in Python for now
        # In production, you'd want to use MongoDB's text search or regex
        medications = await self.get_medications_by_user(user_id)
        return [med for med in medications if search_term.lower() in med.name.lower()]
    
    async def get_medication_stats(self, user_id: str) -> dict:
        """Get medication statistics for a user."""
        medications = await self.get_medications_by_user(user_id, active_only=False)
        
        active_medications = [m for m in medications if m.status == MedicationStatus.ACTIVE]
        total_medications = len(medications)
        active_count = len(active_medications)
        
        # Count by frequency
        frequency_counts = {}
        for med in active_medications:
            frequency_counts[med.schedule.frequency] = frequency_counts.get(med.schedule.frequency, 0) + 1
        
        # Count total daily reminders
        total_daily_reminders = sum(len(med.schedule.times) for med in active_medications)
        
        return {
            "total_medications": total_medications,
            "active_medications": active_count,
            "inactive_medications": total_medications - active_count,
            "frequency_distribution": frequency_counts,
            "total_daily_reminders": total_daily_reminders,
            "average_reminders_per_medication": total_daily_reminders / active_count if active_count > 0 else 0
        }


# Global instance
medication_repository = MedicationRepository()
