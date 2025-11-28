"""
Prescription Router for MediAssist
Provides endpoints for uploading and managing prescription images.
"""

from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from fastapi.responses import FileResponse
from typing import List, Optional
import os
import aiofiles
from pathlib import Path
import uuid

from app.services.prescription_service import prescription_service
from pydantic import BaseModel, Field
from typing import Optional, List

router = APIRouter(prefix="/prescriptions", tags=["prescriptions"])
class ManualPrescriptionInput(BaseModel):
    user_id: str
    disease: Optional[str] = None
    doctor_name: Optional[str] = None
    medicine: str = Field(..., description="Medication name")
    dosage: Optional[str] = Field(None, description="Dosage text like '500 mg'")
    timing: Optional[List[str]] = Field(default=None, description="Times like ['08:00','20:00'] or ['as_needed']")
    schedule: Optional[str] = Field(default="daily", description="daily|twice_daily|three_times_daily|weekly|as_needed")


@router.post("/manual")
async def add_manual_prescription(payload: ManualPrescriptionInput):
    """Create a prescription and medication records from manual user input."""
    try:
        # Validate payload
        if not payload.user_id or not payload.user_id.strip():
            raise HTTPException(status_code=400, detail="User ID is required and cannot be empty")
        if not payload.medicine or not payload.medicine.strip():
            raise HTTPException(status_code=400, detail="Medicine name is required and cannot be empty")
        
        result = await prescription_service.add_manual_entry(
            user_id=payload.user_id.strip(),
            disease=payload.disease.strip() if payload.disease else None,
            doctor_name=payload.doctor_name.strip() if payload.doctor_name else None,
            medicine=payload.medicine.strip(),
            dosage_text=payload.dosage.strip() if payload.dosage else None,
            timing=payload.timing,
            schedule=payload.schedule or "daily",
        )
        return {"success": True, **result}
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        print(f"[PrescriptionAPI] Manual entry failed: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to create manual prescription: {str(e)}")


@router.post("/upload/{user_id}")
async def upload_prescription(
    user_id: str,
    file: UploadFile = File(...)
):
    """
    Upload a prescription image and process it using OCR.
    
    Args:
        user_id: User identifier
        file: Prescription image file (jpg, jpeg, png, pdf)
    
    Returns:
        Processing results with extracted medication information
    """
    try:
        # Validate file type
        if not file.content_type or not file.content_type.startswith('image/'):
            raise HTTPException(
                status_code=400, 
                detail="Only image files are supported (jpg, jpeg, png)"
            )
        
        # Validate file size (max 10MB)
        file_size = 0
        content = await file.read()
        file_size = len(content)
        
        if file_size > 10 * 1024 * 1024:  # 10MB
            raise HTTPException(
                status_code=400,
                detail="File size too large. Maximum size is 10MB."
            )
        
        # Generate unique filename
        file_extension = Path(file.filename).suffix.lower()
        if file_extension not in ['.jpg', '.jpeg', '.png']:
            raise HTTPException(
                status_code=400,
                detail="Invalid file format. Only JPG, JPEG, and PNG are supported."
            )
        
        unique_filename = f"{user_id}_{uuid.uuid4()}{file_extension}"
        file_path = prescription_service.uploads_dir / unique_filename
        
        # Save file
        async with aiofiles.open(file_path, 'wb') as f:
            await f.write(content)
        
        print(f"[PrescriptionAPI] File saved: {file_path}")
        
        # Process prescription
        result = await prescription_service.process_prescription_image(
            user_id=user_id,
            image_path=str(file_path),
            filename=file.filename
        )
        
        if result["success"]:
            return {
                "success": True,
                "message": "Prescription processed successfully",
                "prescription_id": result["prescription_id"],
                "extracted_text": result["extracted_text"],
                "medications": result["medications"],
                "doctor_name": result["doctor_name"],
                "prescription_date": result["prescription_date"],
                "confidence_score": result["confidence_score"],
                "filename": file.filename
            }
        else:
            # Clean up file if processing failed
            try:
                os.remove(file_path)
            except:
                pass
            
            raise HTTPException(
                status_code=500,
                detail=f"Failed to process prescription: {result['error']}"
            )
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"[PrescriptionAPI] Upload failed: {e}")
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@router.get("/user/{user_id}")
async def get_user_prescriptions(user_id: str):
    """
    Get all prescriptions for a user.
    
    Args:
        user_id: User identifier
    
    Returns:
        List of user's prescriptions with extracted information
    """
    try:
        prescriptions = await prescription_service.get_user_prescriptions(user_id)
        
        return {
            "success": True,
            "prescriptions": prescriptions,
            "count": len(prescriptions)
        }
    
    except Exception as e:
        print(f"[PrescriptionAPI] Failed to get prescriptions: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get prescriptions: {str(e)}")


@router.get("/{prescription_id}/image")
async def get_prescription_image(prescription_id: str, user_id: str):
    """
    Get the image file for a specific prescription.
    
    Args:
        prescription_id: Prescription identifier
        user_id: User identifier (for security)
    
    Returns:
        Image file
    """
    try:
        from app.repositories.prescription_repository import prescription_repository
        
        prescription = await prescription_repository.find_by_user_id_and_prescription_id(
            user_id, prescription_id
        )
        
        if not prescription:
            raise HTTPException(status_code=404, detail="Prescription not found")
        
        image_path = prescription.image_path
        filename = prescription.image_filename
        
        if not os.path.exists(image_path):
            raise HTTPException(status_code=404, detail="Image file not found")
        
        return FileResponse(
            image_path,
            media_type='image/jpeg',
            filename=filename
        )
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"[PrescriptionAPI] Failed to get image: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get image: {str(e)}")


@router.delete("/{prescription_id}")
async def delete_prescription(prescription_id: str, user_id: str):
    """
    Delete a prescription and its associated files.
    
    Args:
        prescription_id: Prescription identifier
        user_id: User identifier (for security)
    
    Returns:
        Deletion confirmation
    """
    try:
        success = await prescription_service.delete_prescription(prescription_id, user_id)
        
        if success:
            return {
                "success": True,
                "message": "Prescription deleted successfully"
            }
        else:
            raise HTTPException(status_code=404, detail="Prescription not found")
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"[PrescriptionAPI] Failed to delete prescription: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to delete prescription: {str(e)}")


@router.get("/{prescription_id}/details")
async def get_prescription_details(prescription_id: str, user_id: str):
    """
    Get detailed information for a specific prescription.
    
    Args:
        prescription_id: Prescription identifier
        user_id: User identifier (for security)
    
    Returns:
        Detailed prescription information
    """
    try:
        from app.repositories.prescription_repository import prescription_repository
        
        prescription = await prescription_repository.find_by_user_id_and_prescription_id(
            user_id, prescription_id
        )
        
        if not prescription:
            raise HTTPException(status_code=404, detail="Prescription not found")
        
        return {
            "success": True,
            "prescription": {
                "id": str(prescription.id),
                "filename": prescription.image_filename,
                "extracted_text": prescription.extracted_text,
                "medications": prescription.medications_json,
                "doctor_name": prescription.doctor_name,
                "prescription_date": prescription.prescription_date,
                "confidence_score": prescription.confidence_score,
                "created_at": prescription.created_at.isoformat() if prescription.created_at else None
            }
        }
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"[PrescriptionAPI] Failed to get prescription details: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get prescription details: {str(e)}")


@router.post("/{prescription_id}/reprocess")
async def reprocess_prescription(prescription_id: str, user_id: str):
    """
    Reprocess a prescription image with updated OCR settings.
    
    Args:
        prescription_id: Prescription identifier
        user_id: User identifier (for security)
    
    Returns:
        Updated processing results
    """
    try:
        from app.repositories.prescription_repository import prescription_repository
        
        prescription = await prescription_repository.find_by_user_id_and_prescription_id(
            user_id, prescription_id
        )
        
        if not prescription:
            raise HTTPException(status_code=404, detail="Prescription not found")
        
        image_path = prescription.image_path
        filename = prescription.image_filename
        
        if not os.path.exists(image_path):
            raise HTTPException(status_code=404, detail="Image file not found")
        
        # Reprocess the prescription
        result = await prescription_service.process_prescription_image(
            user_id=user_id,
            image_path=image_path,
            filename=filename
        )
        
        if result["success"]:
            # Update database with new results
            await prescription_repository.update_prescription(
                prescription_id=prescription_id,
                user_id=user_id,
                extracted_text=result["extracted_text"],
                medications_json=result["medications"],
                doctor_name=result["doctor_name"],
                prescription_date=result["prescription_date"],
                confidence_score=result["confidence_score"]
            )
            
            return {
                "success": True,
                "message": "Prescription reprocessed successfully",
                "extracted_text": result["extracted_text"],
                "medications": result["medications"],
                "doctor_name": result["doctor_name"],
                "prescription_date": result["prescription_date"],
                "confidence_score": result["confidence_score"]
            }
        else:
            raise HTTPException(
                status_code=500,
                detail=f"Failed to reprocess prescription: {result['error']}"
            )
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"[PrescriptionAPI] Failed to reprocess prescription: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to reprocess prescription: {str(e)}")


@router.get("/stats/{user_id}")
async def get_prescription_stats(user_id: str):
    """
    Get statistics about user's prescriptions.
    
    Args:
        user_id: User identifier
    
    Returns:
        Prescription statistics
    """
    try:
        from app.repositories.prescription_repository import prescription_repository
        
        stats = await prescription_repository.get_user_stats(user_id)
        
        return {
            "success": True,
            "stats": stats
        }
    
    except Exception as e:
        print(f"[PrescriptionAPI] Failed to get stats: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get stats: {str(e)}")
