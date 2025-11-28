"""
Prescription Repository for MongoDB operations
"""

from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from app.models.prescription import Prescription, ExtractedMedication, PrescriptionMetadata
from app.repositories.user_repository import user_repository


class PrescriptionRepository:
    """Repository for Prescription document operations."""
    
    @staticmethod
    async def create_prescription(
        user_id: str,
        image_path: str,
        image_filename: str,
        extracted_text: Optional[str] = None,
        medications: Optional[List[ExtractedMedication]] = None,
        doctor_name: Optional[str] = None,
        pharmacy_info: Optional[str] = None,
        prescription_date: Optional[str] = None,
        confidence_score: float = 0.0,
        processing_metadata: Optional[PrescriptionMetadata] = None
    ) -> Prescription:
        """Create a new prescription."""
        prescription = Prescription(
            user_id=user_id,
            image_path=image_path,
            image_filename=image_filename,
            extracted_text=extracted_text,
            medications=medications or [],
            doctor_name=doctor_name,
            pharmacy_info=pharmacy_info,
            prescription_date=prescription_date,
            confidence_score=confidence_score,
            processing_metadata=processing_metadata or PrescriptionMetadata(),
            is_processed=True
        )
        
        await prescription.save()
        print(f"[PrescriptionRepository] Created prescription: {prescription.id}")
        return prescription
    
    @staticmethod
    async def find_by_id(prescription_id: str) -> Optional[Prescription]:
        """Find prescription by ID."""
        try:
            from bson import ObjectId
            return await Prescription.get(ObjectId(prescription_id))
        except Exception:
            return None
    
    @staticmethod
    async def find_by_user_id(user_id: str) -> List[Prescription]:
        """Find all prescriptions for a user."""
        return await Prescription.find_by_user_id(user_id)
    
    @staticmethod
    async def find_by_user_id_and_prescription_id(
        user_id: str, 
        prescription_id: str
    ) -> Optional[Prescription]:
        """Find prescription by user ID and prescription ID."""
        prescription = await PrescriptionRepository.find_by_id(prescription_id)
        if prescription and prescription.user_id == user_id:
            return prescription
        return None
    
    @staticmethod
    async def find_recent_by_user_id(user_id: str, days: int = 30) -> List[Prescription]:
        """Find recent prescriptions for a user."""
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=days)
        return await Prescription.find_by_user_id_and_date_range(user_id, start_date, end_date)
    
    @staticmethod
    async def find_by_doctor(user_id: str, doctor_name: str) -> List[Prescription]:
        """Find prescriptions by doctor name for a user."""
        return await Prescription.find(
            Prescription.user_id == user_id,
            Prescription.doctor_name == doctor_name
        ).to_list()
    
    @staticmethod
    async def find_by_medication_name(user_id: str, medication_name: str) -> List[Prescription]:
        """Find prescriptions containing a specific medication."""
        # Get all prescriptions for user and filter in Python
        all_prescriptions = await Prescription.find(Prescription.user_id == user_id).to_list()
        
        # Filter prescriptions that contain the medication
        matching_prescriptions = []
        for prescription in all_prescriptions:
            for medication in prescription.medications:
                if medication.name and medication_name.lower() in medication.name.lower():
                    matching_prescriptions.append(prescription)
                    break
        
        return matching_prescriptions
    
    @staticmethod
    async def update_prescription(
        prescription_id: str,
        user_id: str,
        **updates
    ) -> Optional[Prescription]:
        """Update prescription with provided fields."""
        prescription = await PrescriptionRepository.find_by_user_id_and_prescription_id(
            user_id, prescription_id
        )
        if not prescription:
            return None
        
        # Update fields
        for field, value in updates.items():
            if hasattr(prescription, field):
                setattr(prescription, field, value)
        
        prescription.update_timestamp()
        await prescription.save()
        
        print(f"[PrescriptionRepository] Updated prescription: {prescription_id}")
        return prescription
    
    @staticmethod
    async def add_medication(
        prescription_id: str,
        user_id: str,
        medication: ExtractedMedication
    ) -> Optional[Prescription]:
        """Add medication to prescription."""
        prescription = await PrescriptionRepository.find_by_user_id_and_prescription_id(
            user_id, prescription_id
        )
        if not prescription:
            return None
        
        await prescription.add_medication(medication)
        return prescription
    
    @staticmethod
    async def update_confidence_score(
        prescription_id: str,
        user_id: str,
        confidence_score: float
    ) -> Optional[Prescription]:
        """Update prescription confidence score."""
        prescription = await PrescriptionRepository.find_by_user_id_and_prescription_id(
            user_id, prescription_id
        )
        if not prescription:
            return None
        
        await prescription.update_confidence_score(confidence_score)
        return prescription
    
    @staticmethod
    async def add_tag(
        prescription_id: str,
        user_id: str,
        tag: str
    ) -> Optional[Prescription]:
        """Add tag to prescription."""
        prescription = await PrescriptionRepository.find_by_user_id_and_prescription_id(
            user_id, prescription_id
        )
        if not prescription:
            return None
        
        await prescription.add_tag(tag)
        return prescription
    
    @staticmethod
    async def update_notes(
        prescription_id: str,
        user_id: str,
        notes: str
    ) -> Optional[Prescription]:
        """Update prescription notes."""
        prescription = await PrescriptionRepository.find_by_user_id_and_prescription_id(
            user_id, prescription_id
        )
        if not prescription:
            return None
        
        await prescription.update_notes(notes)
        return prescription
    
    @staticmethod
    async def delete_prescription(
        prescription_id: str,
        user_id: str
    ) -> bool:
        """Delete prescription."""
        prescription = await PrescriptionRepository.find_by_user_id_and_prescription_id(
            user_id, prescription_id
        )
        if not prescription:
            return False
        
        await prescription.delete()
        print(f"[PrescriptionRepository] Deleted prescription: {prescription_id}")
        return True
    
    @staticmethod
    async def get_user_stats(user_id: str) -> Dict[str, Any]:
        """Get prescription statistics for a user."""
        return await Prescription.get_user_stats(user_id)
    
    @staticmethod
    async def search_prescriptions(
        user_id: str,
        query: str,
        limit: int = 10
    ) -> List[Prescription]:
        """Search prescriptions by text content, doctor name, or medication."""
        prescriptions = await Prescription.find(
            Prescription.user_id == user_id
        ).limit(limit * 2).to_list()  # Get more to filter
        
        # Filter by query
        filtered_prescriptions = []
        query_lower = query.lower()
        
        for prescription in prescriptions:
            # Search in extracted text
            if prescription.extracted_text and query_lower in prescription.extracted_text.lower():
                filtered_prescriptions.append(prescription)
                continue
            
            # Search in doctor name
            if prescription.doctor_name and query_lower in prescription.doctor_name.lower():
                filtered_prescriptions.append(prescription)
                continue
            
            # Search in medication names
            for medication in prescription.medications:
                if medication.name and query_lower in medication.name.lower():
                    filtered_prescriptions.append(prescription)
                    break
        
        return filtered_prescriptions[:limit]
    
    @staticmethod
    async def get_high_confidence_prescriptions(
        user_id: str,
        threshold: float = 0.7
    ) -> List[Prescription]:
        """Get prescriptions with confidence above threshold."""
        return await Prescription.find(
            Prescription.user_id == user_id,
            Prescription.confidence_score >= threshold
        ).sort("-confidence_score").to_list()
    
    @staticmethod
    async def get_recent_medications(user_id: str, days: int = 90) -> List[str]:
        """Get unique medication names from recent prescriptions."""
        prescriptions = await PrescriptionRepository.find_recent_by_user_id(user_id, days)
        medications = set()
        
        for prescription in prescriptions:
            for medication in prescription.medications:
                if medication.name:
                    medications.add(medication.name)
        
        return list(medications)
    
    @staticmethod
    async def get_doctors_list(user_id: str) -> List[str]:
        """Get list of unique doctor names for a user."""
        pipeline = [
            {"$match": {"user_id": user_id}},
            {"$group": {"_id": "$doctor_name"}},
            {"$match": {"_id": {"$ne": None}}},
            {"$sort": {"_id": 1}}
        ]
        
        results = await Prescription.aggregate(pipeline).to_list()
        return [result["_id"] for result in results]
    
    @staticmethod
    async def bulk_create_from_extracted_data(
        user_id: str,
        prescriptions_data: List[Dict[str, Any]]
    ) -> List[Prescription]:
        """Bulk create prescriptions from extracted data."""
        prescriptions = []
        
        for data in prescriptions_data:
            medications = []
            for med_data in data.get("medications", []):
                medication = ExtractedMedication(
                    name=med_data.get("name", ""),
                    dosage=med_data.get("dosage"),
                    frequency=med_data.get("frequency"),
                    instructions=med_data.get("instructions"),
                    confidence=med_data.get("confidence", 0.0)
                )
                medications.append(medication)
            
            prescription = Prescription(
                user_id=user_id,
                image_path=data.get("image_path", ""),
                image_filename=data.get("image_filename", ""),
                extracted_text=data.get("extracted_text"),
                medications=medications,
                doctor_name=data.get("doctor_name"),
                pharmacy_info=data.get("pharmacy_info"),
                prescription_date=data.get("prescription_date"),
                confidence_score=data.get("confidence_score", 0.0),
                is_processed=data.get("is_processed", True)
            )
            prescriptions.append(prescription)
        
        # Bulk insert
        await Prescription.insert_many(prescriptions)
        print(f"[PrescriptionRepository] Bulk created {len(prescriptions)} prescriptions for user {user_id}")
        
        return prescriptions


# Global repository instance
prescription_repository = PrescriptionRepository()
