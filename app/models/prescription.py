"""
Prescription Model for MediAssist MongoDB
"""

from beanie import Document, Indexed
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from bson import ObjectId


class ExtractedMedication(BaseModel):
    """Extracted medication information from prescription."""
    name: str = Field(..., description="Medication name")
    dosage: Optional[str] = Field(None, description="Medication dosage")
    frequency: Optional[str] = Field(None, description="How often to take medication")
    instructions: Optional[str] = Field(None, description="Additional instructions")
    confidence: float = Field(default=0.0, description="Confidence score for extraction")


class PrescriptionMetadata(BaseModel):
    """Metadata about the prescription processing."""
    processing_time: Optional[float] = Field(None, description="Time taken to process in seconds")
    ocr_engine: str = Field(default="tesseract", description="OCR engine used")
    image_quality_score: Optional[float] = Field(None, description="Image quality score")
    text_confidence: Optional[float] = Field(None, description="OCR text confidence")


class Prescription(Document):
    """Prescription document model for MongoDB."""
    
    # Basic prescription information
    user_id: Indexed(str) = Field(..., description="User who uploaded the prescription")
    image_path: str = Field(..., description="Path to the prescription image file")
    image_filename: str = Field(..., description="Original filename of the uploaded image")
    
    # Extracted information
    extracted_text: Optional[str] = Field(None, description="Text extracted from prescription via OCR")
    medications: List[ExtractedMedication] = Field(default_factory=list, description="List of extracted medications")
    
    # Prescription details
    doctor_name: Optional[str] = Field(None, description="Doctor name extracted from prescription")
    pharmacy_info: Optional[str] = Field(None, description="Pharmacy information")
    prescription_date: Optional[str] = Field(None, description="Date on the prescription")
    
    # Processing information
    is_processed: bool = Field(default=False, description="Whether prescription has been processed")
    confidence_score: float = Field(default=0.0, description="Overall confidence score for extraction")
    processing_metadata: PrescriptionMetadata = Field(default_factory=PrescriptionMetadata)
    
    # System fields
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    # Additional data
    tags: List[str] = Field(default_factory=list, description="Tags for categorization")
    notes: Optional[str] = Field(None, description="User notes about the prescription")
    
    class Settings:
        name = "prescriptions"
        indexes = [
            "user_id",
            "created_at",
            "is_processed",
            "confidence_score",
            "doctor_name",
            [("user_id", 1), ("created_at", -1)]  # Compound index for user's prescriptions
        ]

    def update_timestamp(self):
        """Update the updated_at timestamp."""
        self.updated_at = datetime.utcnow()

    @classmethod
    async def find_by_user_id(cls, user_id: str) -> List["Prescription"]:
        """Find all prescriptions for a user, ordered by creation date."""
        return await cls.find(cls.user_id == user_id).sort("-created_at").to_list()

    @classmethod
    async def find_by_user_id_and_date_range(
        cls, 
        user_id: str, 
        start_date: datetime, 
        end_date: datetime
    ) -> List["Prescription"]:
        """Find prescriptions for a user within a date range."""
        return await cls.find(
            cls.user_id == user_id,
            cls.created_at >= start_date,
            cls.created_at <= end_date
        ).sort("-created_at").to_list()

    @classmethod
    async def find_by_doctor(cls, doctor_name: str) -> List["Prescription"]:
        """Find prescriptions by doctor name."""
        return await cls.find(cls.doctor_name == doctor_name).to_list()

    @classmethod
    async def find_by_medication(cls, medication_name: str) -> List["Prescription"]:
        """Find prescriptions containing a specific medication."""
        # Use aggregation pipeline to search in medications array
        pipeline = [
            {"$match": {"medications.name": medication_name}}
        ]
        
        results = await cls.aggregate(pipeline).to_list()
        prescriptions = []
        for result in results:
            # Remove the _id field and create a new Prescription instance
            result.pop('_id', None)
            prescriptions.append(cls(**result))
        return prescriptions

    @classmethod
    async def get_user_stats(cls, user_id: str) -> Dict[str, Any]:
        """Get prescription statistics for a user."""
        pipeline = [
            {"$match": {"user_id": user_id}},
            {
                "$group": {
                    "_id": None,
                    "total_prescriptions": {"$sum": 1},
                    "processed_prescriptions": {
                        "$sum": {"$cond": [{"$eq": ["$is_processed", True]}, 1, 0]}
                    },
                    "average_confidence": {"$avg": "$confidence_score"},
                    "recent_prescriptions": {
                        "$sum": {
                            "$cond": [
                                {
                                    "$gte": [
                                        "$created_at",
                                        datetime.utcnow().replace(day=1)  # Last 30 days
                                    ]
                                },
                                1,
                                0
                            ]
                        }
                    }
                }
            }
        ]
        
        result = await cls.aggregate(pipeline).to_list()
        if result:
            stats = result[0]
            stats.pop("_id", None)
            stats["processing_rate"] = (
                (stats["processed_prescriptions"] / stats["total_prescriptions"] * 100)
                if stats["total_prescriptions"] > 0 else 0
            )
            return stats
        else:
            return {
                "total_prescriptions": 0,
                "processed_prescriptions": 0,
                "average_confidence": 0,
                "recent_prescriptions": 0,
                "processing_rate": 0
            }

    async def add_medication(self, medication: ExtractedMedication):
        """Add a medication to the prescription."""
        self.medications.append(medication)
        self.update_timestamp()
        await self.save()

    async def update_confidence_score(self, score: float):
        """Update the confidence score."""
        self.confidence_score = score
        self.update_timestamp()
        await self.save()

    async def mark_as_processed(self):
        """Mark prescription as processed."""
        self.is_processed = True
        self.update_timestamp()
        await self.save()

    async def add_tag(self, tag: str):
        """Add a tag to the prescription."""
        if tag not in self.tags:
            self.tags.append(tag)
            self.update_timestamp()
            await self.save()

    async def update_notes(self, notes: str):
        """Update prescription notes."""
        self.notes = notes
        self.update_timestamp()
        await self.save()

    def get_medication_names(self) -> List[str]:
        """Get list of medication names."""
        return [med.name for med in self.medications if med.name]

    def get_high_confidence_medications(self, threshold: float = 0.7) -> List[ExtractedMedication]:
        """Get medications with confidence above threshold."""
        return [med for med in self.medications if med.confidence >= threshold]

    def to_dict(self) -> Dict[str, Any]:
        """Convert prescription to dictionary."""
        return {
            "id": str(self.id),
            "user_id": self.user_id,
            "image_path": self.image_path,
            "image_filename": self.image_filename,
            "extracted_text": self.extracted_text,
            "medications": [med.dict() for med in self.medications],
            "doctor_name": self.doctor_name,
            "pharmacy_info": self.pharmacy_info,
            "prescription_date": self.prescription_date,
            "is_processed": self.is_processed,
            "confidence_score": self.confidence_score,
            "processing_metadata": self.processing_metadata.dict(),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "tags": self.tags,
            "notes": self.notes
        }

    def to_api_response(self) -> Dict[str, Any]:
        """Convert to API response format."""
        return {
            "prescription_id": str(self.id),
            "filename": self.image_filename,
            "extracted_text": self.extracted_text,
            "medications": [med.dict() for med in self.medications],
            "doctor_name": self.doctor_name,
            "prescription_date": self.prescription_date,
            "confidence_score": self.confidence_score,
            "created_at": self.created_at.isoformat(),
            "tags": self.tags,
            "notes": self.notes
        }
