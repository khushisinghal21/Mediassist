"""
Prescription Processing Service for MediAssist
Handles prescription image upload, OCR text extraction, and medication parsing.
"""

import os
import uuid
import json
import re
from typing import Dict, List, Optional, Tuple
from pathlib import Path
from PIL import Image
import cv2
import numpy as np
import pytesseract
from datetime import datetime

from app.repositories.prescription_repository import prescription_repository
from app.repositories.user_repository import user_repository
from app.models.prescription import ExtractedMedication
from app.repositories.medication_repository import medication_repository
from app.models.medication import (
    MedicationDosage,
    MedicationSchedule,
    MedicationFrequency,
)


class PrescriptionService:
    """Service for processing prescription images and extracting medication information."""
    
    def __init__(self):
        self.uploads_dir = Path("app/static/uploads/prescriptions")
        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        
        # Configure Tesseract path automatically if available
        try:
            possible_paths = [
                "/opt/homebrew/bin/tesseract",  # macOS (Apple Silicon)
                "/usr/local/bin/tesseract",    # macOS (Intel Homebrew)
                "/usr/bin/tesseract",           # Linux
            ]
            for candidate in possible_paths:
                if os.path.exists(candidate):
                    pytesseract.pytesseract.tesseract_cmd = candidate
                    break
        except Exception:
            pass
        # For macOS with Homebrew: pytesseract.pytesseract.tesseract_cmd = '/opt/homebrew/bin/tesseract'
        # For Linux: pytesseract.pytesseract.tesseract_cmd = '/usr/bin/tesseract'
        # For Windows: pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
        
        # Common medication patterns for extraction
        self.medication_patterns = [
            # Pattern 1: "Take [Medication] [Dosage] [Frequency] [with Instructions]"
            r'(?i)take\s+([A-Za-z][A-Za-z\s]*?)\s+(\d+\s*(?:mg|mcg|ml|g))\s+([^,\n\r]+?)(?:\s+with\s+([^\n\r]+))?',
            # Pattern 2: "[Medication] [Dosage] [Frequency] [with Instructions]"
            r'(?i)([A-Za-z][A-Za-z\s]*?)\s+(\d+\s*(?:mg|mcg|ml|g))\s+(once|twice|daily|three times|[^,\n\r]+?)(?:\s+with\s+([^\n\r]+))?',
            # Pattern 3: Simple "[Medication] [Dosage]" pattern
            r'(?i)([A-Za-z][A-Za-z\s]*?)\s+(\d+\s*(?:mg|mcg|ml|g))',
        ]
        
        # Doctor name patterns
        self.doctor_patterns = [
            r'(?i)(?:dr\.?|doctor)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',
            r'(?i)(?:prescribed by|prescriber):\s*([^\n\r]+)',
        ]
        
        # Date patterns
        self.date_patterns = [
            r'(?i)(?:date|prescription date):\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})',
            r'(?i)(?:date|prescription date):\s*(\d{4}[/-]\d{1,2}[/-]\d{1,2})',
            r'(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})',
        ]
    
    def preprocess_image(self, image_path: str) -> str:
        """Preprocess image for better OCR results: grayscale, denoise, upscale, deskew, threshold, morphology."""
        try:
            # Read image
            img = cv2.imread(image_path)
            if img is None:
                raise ValueError("Could not read image")
            
            # Convert to grayscale
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            
            # Upscale to help OCR on small text
            scale_factor = 1.5 if max(gray.shape) < 1800 else 1.0
            if scale_factor != 1.0:
                new_size = (int(gray.shape[1] * scale_factor), int(gray.shape[0] * scale_factor))
                gray = cv2.resize(gray, new_size, interpolation=cv2.INTER_CUBIC)
            
            # Denoise
            denoised = cv2.fastNlMeansDenoising(gray, h=10)
            
            # Deskew (estimate using image moments)
            coords = np.column_stack(np.where(denoised > 0))
            angle = 0.0
            if coords.size > 0:
                rect = cv2.minAreaRect(coords)
                angle = rect[-1]
                if angle < -45:
                    angle = -(90 + angle)
                else:
                    angle = -angle
                (h, w) = denoised.shape[:2]
                center = (w // 2, h // 2)
                M = cv2.getRotationMatrix2D(center, angle, 1.0)
                denoised = cv2.warpAffine(denoised, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
            
            # Adaptive thresholding
            thresh = cv2.adaptiveThreshold(
                denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 5
            )
            
            # Morphological operations to clean up
            kernel = np.ones((2, 2), np.uint8)
            cleaned = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel)
            
            # Save processed image
            processed_path = str(image_path).replace('.', '_processed.')
            cv2.imwrite(processed_path, cleaned)
            
            return processed_path
            
        except Exception as e:
            print(f"[PrescriptionService] Image preprocessing failed: {e}")
            return image_path  # Return original if preprocessing fails
    
    def extract_text_from_image(self, image_path: str) -> str:
        """Extract text from prescription image using OCR with multi-pass fallback strategies."""
        try:
            # Preprocess image for better OCR
            processed_path = self.preprocess_image(image_path)
            
            # Try multiple OCR configs to maximize extraction
            ocr_configs = [
                "--oem 1 --psm 6",   # LSTM engine, assume a block of text
                "--oem 1 --psm 11",  # Sparse text
                "--oem 1 --psm 4",   # Column text
            ]
            text = ""
            for cfg in ocr_configs:
                try:
                    attempt = pytesseract.image_to_string(
                        Image.open(processed_path),
                        lang='eng',
                        config=cfg
                    )
                    if attempt and len(attempt.strip()) > len(text.strip()):
                        text = attempt
                except Exception as inner_e:
                    print(f"[PrescriptionService] OCR attempt failed ({cfg}): {inner_e}")
            
            # Clean up processed file
            if processed_path != image_path:
                try:
                    os.remove(processed_path)
                except:
                    pass
            
            return self._normalize_text(text)
            
        except Exception as e:
            print(f"[PrescriptionService] OCR extraction failed: {e}")
            return ""

    def _normalize_text(self, text: str) -> str:
        """Normalize OCR text: unify quotes, remove extra spaces, fix hyphenated line breaks."""
        if not text:
            return ""
        # Replace fancy quotes with ASCII
        text = text.replace('“', '"').replace('”', '"').replace("’", "'")
        # Fix hyphenated line breaks
        text = re.sub(r"-\n", "", text)
        # Collapse excessive whitespace
        text = re.sub(r"[ \t]+", " ", text)
        # Normalize newlines
        lines = [ln.strip() for ln in text.splitlines()]
        return "\n".join([ln for ln in lines if ln])
    
    def extract_medications(self, text: str) -> List[Dict]:
        """Extract medication information from OCR text with robust patterns and multi-line windows."""
        medications: List[Dict] = []
        try:
            lines = [ln.strip() for ln in text.split('\n') if ln.strip()]
            # Slide a window of up to 3 lines to catch split tokens
            windows = []
            for i in range(len(lines)):
                chunk = lines[i]
                if i + 1 < len(lines):
                    chunk2 = chunk + " " + lines[i + 1]
                    windows.append(chunk2)
                if i + 2 < len(lines):
                    chunk3 = chunk + " " + lines[i + 1] + " " + lines[i + 2]
                    windows.append(chunk3)
                windows.append(chunk)
            
            for segment in windows:
                med = self._extract_medication_from_segment(segment)
                if med:
                    medications.append(med)
            
            # Deduplicate
            seen = set()
            unique_medications: List[Dict] = []
            for med in medications:
                key = (med.get('name', '').lower(), med.get('dosage', '').lower())
                if key not in seen and med.get('name'):
                    seen.add(key)
                    unique_medications.append(med)
            print(f"[PrescriptionService] Extracted {len(unique_medications)} unique medications")
            return unique_medications
        except Exception as e:
            print(f"[PrescriptionService] Medication extraction failed: {e}")
            return []
    
    def _extract_medication_from_segment(self, line: str) -> Optional[Dict]:
        """Extract medication information from a text segment (1-3 lines)."""
        try:
            line_lower = line.lower()
            
            # Skip lines that don't contain medication indicators
            if not any(indicator in line_lower for indicator in ['mg', 'mcg', 'ml', 'g', 'tablet', 'pill', 'cap', 'od', 'bd', 'tid', 'qid', 'hs', 'prn', 'sos']):
                return None
            
            # Pattern 1: "Take [Medication] [Dosage] [Frequency] [with Instructions]"
            take_pattern = r'(?i)take\s+([A-Za-z][A-Za-z\s]*?)\s+(\d+\s*(?:mg|mcg|ml|g))\s+(once|twice|daily|three times|[^,\n\r]*?)(?:\s+with\s+([^\n\r]+))?'
            match = re.search(take_pattern, line)
            if match:
                name, dosage, frequency, with_instructions = match.groups()
                instructions = f"{frequency.strip()}"
                if with_instructions:
                    instructions += f" with {with_instructions.strip()}"
                
                return {
                    "name": name.strip(),
                    "dosage": dosage.strip(),
                    "frequency": self._normalize_frequency(frequency.strip()),
                    "instructions": instructions,
                    "confidence": 0.9
                }
            
            # Pattern 2: "[Medication] [Dosage] [Frequency] [with Instructions]"
            med_pattern = r'(?i)([A-Za-z][A-Za-z\s]*?)\s+(\d+\s*(?:mg|mcg|ml|g))\s+([^,\n\r]+)(?:\s+with\s+([^\n\r]+))?'
            match = re.search(med_pattern, line)
            if match:
                name, dosage, frequency, with_instructions = match.groups()
                instructions = f"{frequency.strip()}"
                if with_instructions:
                    instructions += f" with {with_instructions.strip()}"
                
                return {
                    "name": name.strip(),
                    "dosage": dosage.strip(),
                    "frequency": self._normalize_frequency(frequency.strip()),
                    "instructions": instructions,
                    "confidence": 0.8
                }
            
            # Pattern 3: Simple "[Medication] [Dosage]"
            simple_pattern = r'(?i)([A-Za-z][A-Za-z\s]*?)\s+(\d+\s*(?:mg|mcg|ml|g))'
            match = re.search(simple_pattern, line)
            if match:
                name, dosage = match.groups()
                
                return {
                    "name": name.strip(),
                    "dosage": dosage.strip(),
                    "frequency": self._normalize_frequency(self._parse_frequency_tokens(line_lower) or "daily"),
                    "instructions": "Take as prescribed",
                    "confidence": 0.7
                }
            
            # Pattern 4: Frequency tokens without explicit dosage (e.g., "Paracetamol OD", "Amox BD", "Atorvastatin 1-0-1")
            freq_tokens = self._parse_frequency_tokens(line_lower)
            if freq_tokens:
                name_match = re.search(r'(?i)([A-Za-z][A-Za-z\s]{2,})', line)
                name = name_match.group(1).strip() if name_match else ""
                if name:
                    return {
                        "name": name,
                        "dosage": "",
                        "frequency": self._normalize_frequency(freq_tokens),
                        "instructions": freq_tokens,
                        "confidence": 0.6
                    }
            
            return None
            
        except Exception as e:
            print(f"[PrescriptionService] Segment parsing failed for '{line}': {e}")
            return None
    
    def _normalize_frequency(self, frequency: str) -> str:
        """Normalize frequency string to standard values."""
        freq_lower = frequency.lower()
        
        if any(word in freq_lower for word in ["once", "daily", "every day", "od", "1-0-0", "0-0-1", "hs"]):
            return "daily"
        elif any(word in freq_lower for word in ["twice", "two times", "2x", "bd", "1-0-1"]):
            return "twice_daily"
        elif any(word in freq_lower for word in ["three times", "three", "3x", "tid", "1-1-1"]):
            return "three_times_daily"
        elif any(word in freq_lower for word in ["weekly", "once a week"]):
            return "weekly"
        elif any(word in freq_lower for word in ["as needed", "prn", "when needed", "sos"]):
            return "as_needed"
        else:
            return "daily"  # Default

    def _parse_frequency_tokens(self, text_lower: str) -> Optional[str]:
        """Parse shorthand frequency tokens like OD, BD, TID, QID, HS, PRN and numeric schemas like 1-0-1."""
        # Shorthand tokens
        if re.search(r"\bod\b", text_lower):
            return "daily"
        if re.search(r"\bbd\b", text_lower):
            return "twice_daily"
        if re.search(r"\btid\b", text_lower):
            return "three_times_daily"
        if re.search(r"\bqid\b", text_lower):
            return "four_times_daily"
        if re.search(r"\bhs\b", text_lower):
            return "daily"  # at bedtime
        if re.search(r"\b(prn|sos)\b", text_lower):
            return "as_needed"
        # Numeric frequency like 1-0-1, 1-1-1, 0-0-1
        if re.search(r"\b[0-1]-[0-1]-[0-1]\b", text_lower):
            token = re.search(r"\b[0-1]-[0-1]-[0-1]\b", text_lower).group(0)
            if token == "1-0-1":
                return "twice_daily"
            if token == "1-1-1":
                return "three_times_daily"
            if token in ("1-0-0", "0-1-0", "0-0-1"):
                return "daily"
        return None
    
    
    def extract_doctor_info(self, text: str) -> Optional[str]:
        """Extract doctor name from prescription text."""
        try:
            for pattern in self.doctor_patterns:
                match = re.search(pattern, text)
                if match:
                    return match.group(1).strip()
            return None
        except Exception as e:
            print(f"[PrescriptionService] Doctor extraction failed: {e}")
            return None
    
    def extract_prescription_date(self, text: str) -> Optional[str]:
        """Extract prescription date from text."""
        try:
            for pattern in self.date_patterns:
                match = re.search(pattern, text)
                if match:
                    return match.group(1).strip()
            return None
        except Exception as e:
            print(f"[PrescriptionService] Date extraction failed: {e}")
            return None
    
    async def save_prescription(
        self, 
        user_id: str, 
        image_path: str, 
        filename: str,
        extracted_text: str,
        medications: List[Dict],
        doctor_name: Optional[str] = None,
        prescription_date: Optional[str] = None
    ) -> str:
        """Save prescription information to database."""
        try:
            # Calculate confidence score based on extracted information
            confidence_score = self._calculate_confidence_score(extracted_text, medications)
            
            # Ensure user exists in MongoDB
            await user_repository.get_or_create_user(user_id)
            
            # Convert medications to ExtractedMedication objects
            extracted_medications = []
            for med in medications:
                extracted_medications.append(ExtractedMedication(
                    name=med.get('name', ''),
                    dosage=med.get('dosage', ''),
                    frequency=med.get('frequency', ''),
                    instructions=med.get('instructions', ''),
                    confidence=med.get('confidence', 0.7)
                ))
            
            # Create prescription using repository
            prescription = await prescription_repository.create_prescription(
                user_id=user_id,
                image_path=str(image_path),
                image_filename=filename,
                extracted_text=extracted_text,
                medications=extracted_medications,
                doctor_name=doctor_name,
                prescription_date=prescription_date,
                confidence_score=confidence_score
            )
            
            print(f"[PrescriptionService] Prescription saved with ID: {prescription.id}")
            
            # Also create structured Medication entries from extracted data
            try:
                created_medications = await self._create_medications_from_extraction(
                    user_id=user_id,
                    medications=medications,
                    source_prescription_id=str(prescription.id)
                )
                
                # Schedule reminders for created medications
                if created_medications:
                    try:
                        await self._schedule_medication_reminders(created_medications)
                    except Exception as e:
                        print(f"[PrescriptionService] Failed to schedule reminders: {e}")
            except Exception as e:
                print(f"[PrescriptionService] Creating Medication docs failed: {e}")
            return str(prescription.id)
            
        except Exception as e:
            print(f"[PrescriptionService] Failed to save prescription: {e}")
            raise
    
    def _calculate_confidence_score(self, text: str, medications: List[Dict]) -> float:
        """Calculate confidence score for extracted information."""
        try:
            score = 0.0
            
            # Base score for having text
            if text and len(text.strip()) > 10:
                score += 0.3
            
            # Score for medications found
            if medications:
                score += min(0.4, len(medications) * 0.2)
            
            # Score for having dosage information
            for med in medications:
                if med.get('dosage'):
                    score += 0.1
                if med.get('frequency'):
                    score += 0.1
            
            # Score for having doctor/date info
            if any(keyword in text.lower() for keyword in ['dr', 'doctor', 'prescribed']):
                score += 0.1
            
            if any(keyword in text.lower() for keyword in ['date', 'prescription']):
                score += 0.1
            
            return min(1.0, score)
            
        except Exception as e:
            print(f"[PrescriptionService] Confidence calculation failed: {e}")
            return 0.5  # Default confidence

    def _parse_dosage(self, dosage_text: str) -> Optional[MedicationDosage]:
        """Parse a simple dosage string like '500 mg' into MedicationDosage."""
        try:
            if not dosage_text:
                return None
            m = re.search(r"(\d+(?:\.\d+)?)\s*(mg|mcg|ml|g)", dosage_text.lower())
            if not m:
                return None
            amount = float(m.group(1))
            unit = m.group(2)
            return MedicationDosage(amount=amount, unit=unit)
        except Exception:
            return None

    def _frequency_to_schedule(self, freq: str) -> MedicationSchedule:
        """Map extracted frequency text to a basic MedicationSchedule with default times."""
        freq_map = {
            "daily": (MedicationFrequency.ONCE_DAILY, ["08:00"]),
            "twice_daily": (MedicationFrequency.TWICE_DAILY, ["08:00", "20:00"]),
            "three_times_daily": (MedicationFrequency.THREE_TIMES_DAILY, ["08:00", "14:00", "20:00"]),
            "weekly": (MedicationFrequency.WEEKLY, ["08:00"]),
            "as_needed": (MedicationFrequency.AS_NEEDED, ["as_needed"]),
        }
        mf, times = freq_map.get(freq or "daily", (MedicationFrequency.ONCE_DAILY, ["08:00"]))
        return MedicationSchedule(frequency=mf, times=times)

    async def _schedule_medication_reminders(self, medication_docs: List) -> None:
        """Schedule reminders for medication documents using EnhancedReminderAgent."""
        try:
            # Import here to avoid circular dependencies
            from app.services.enhanced_reminder_agent import EnhancedReminderAgent
            
            # Try multiple ways to get the reminder agent instance
            reminder_agent = None
            
            # Method 1: Try to get from FastAPI app state
            try:
                from fastapi import Request
                # This will work if called from a request context
                # For now, we'll use the global import method
            except:
                pass
            
            # Method 2: Try to get from main module
            try:
                import app.main as main_module
                if hasattr(main_module, 'reminder_agent'):
                    reminder_agent = main_module.reminder_agent
            except:
                pass
            
            # Method 3: Try to access via app.state if available
            try:
                from app.main import app
                if hasattr(app.state, 'reminder_agent'):
                    reminder_agent = app.state.reminder_agent
            except:
                pass
            
            if not reminder_agent:
                print("[PrescriptionService] Reminder agent not available, skipping reminder scheduling")
                print("[PrescriptionService] Reminders will need to be scheduled manually or on next server restart")
                return
            
            # Schedule reminders for each medication
            for medication_doc in medication_docs:
                try:
                    await reminder_agent.schedule_reminders_for_medication(medication_doc)
                    print(f"[PrescriptionService] ✅ Scheduled reminders for {medication_doc.name}")
                except Exception as e:
                    print(f"[PrescriptionService] Failed to schedule reminder for {medication_doc.name}: {e}")
                    
        except Exception as e:
            print(f"[PrescriptionService] Error scheduling medication reminders: {e}")
            import traceback
            traceback.print_exc()
    
    async def _create_medications_from_extraction(self, user_id: str, medications: List[Dict], source_prescription_id: str) -> List:
        """Create Medication documents from extracted prescription data."""
        created_medications = []
        for med in medications:
            name = (med.get("name") or "").strip()
            if not name:
                continue
            dosage_obj = self._parse_dosage(med.get("dosage", "")) or MedicationDosage(amount=1.0, unit="unit")
            schedule_obj = self._frequency_to_schedule(med.get("frequency", "daily"))
            try:
                medication_doc = await medication_repository.create_medication(
                    user_id=user_id,
                    name=name,
                    dosage=dosage_obj,
                    schedule=schedule_obj,
                    instructions=(med.get("instructions") or ""),
                    prescribed_for=(med.get("prescribed_for") or None),
                    source_prescription_id=source_prescription_id,
                )
                created_medications.append(medication_doc)
            except Exception as e:
                print(f"[PrescriptionService] Failed to create medication '{name}': {e}")
        
        return created_medications
    
    async def get_user_prescriptions(self, user_id: str) -> List[Dict]:
        """Get all prescriptions for a user."""
        try:
            prescriptions = await prescription_repository.find_by_user_id(user_id)
            
            result = []
            for prescription in prescriptions:
                result.append({
                    "id": str(prescription.id),
                    "filename": prescription.image_filename,
                    "extracted_text": prescription.extracted_text,
                    "medications": [{"name": med.name, "dosage": med.dosage, "frequency": med.frequency, "instructions": med.instructions} for med in prescription.medications],
                    "doctor_name": prescription.doctor_name,
                    "prescription_date": prescription.prescription_date,
                    "confidence_score": prescription.confidence_score,
                    "created_at": prescription.created_at.isoformat() if prescription.created_at else None
                })
            
            return result
            
        except Exception as e:
            print(f"[PrescriptionService] Failed to get prescriptions: {e}")
            return []
    
    async def delete_prescription(self, prescription_id: str, user_id: str) -> bool:
        """Delete a prescription and its associated files."""
        try:
            # Get prescription to find file path (use find_by_user_id_and_prescription_id for security)
            prescription = await prescription_repository.find_by_user_id_and_prescription_id(
                user_id, prescription_id
            )
            
            if prescription:
                # Delete file (only if image_path exists and is not empty)
                if prescription.image_path and prescription.image_path.strip():
                    try:
                        if os.path.exists(prescription.image_path):
                            os.remove(prescription.image_path)
                            print(f"[PrescriptionService] Deleted image file: {prescription.image_path}")
                    except Exception as e:
                        print(f"[PrescriptionService] Warning: Could not delete image file: {e}")
                
                # Delete database record
                success = await prescription_repository.delete_prescription(prescription_id, user_id)
                
                if success:
                    print(f"[PrescriptionService] Prescription deleted: {prescription_id}")
                    return True
                else:
                    print(f"[PrescriptionService] Failed to delete prescription from database: {prescription_id}")
            else:
                print(f"[PrescriptionService] Prescription not found or user mismatch: {prescription_id} for user {user_id}")
            
            return False
                
        except Exception as e:
            print(f"[PrescriptionService] Failed to delete prescription: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    async def process_prescription_image(
        self, 
        user_id: str, 
        image_path: str, 
        filename: str
    ) -> Dict:
        """Complete prescription processing pipeline."""
        try:
            print(f"[PrescriptionService] Processing prescription for user {user_id}")
            
            # Extract text using OCR
            extracted_text = self.extract_text_from_image(image_path)
            print(f"[PrescriptionService] Extracted text length: {len(extracted_text)}")
            
            # Extract medications
            medications = self.extract_medications(extracted_text)
            print(f"[PrescriptionService] Found {len(medications)} medications")
            
            # Extract doctor info
            doctor_name = self.extract_doctor_info(extracted_text)
            
            # Extract prescription date
            prescription_date = self.extract_prescription_date(extracted_text)
            
            # Save to database
            prescription_id = await self.save_prescription(
                user_id=user_id,
                image_path=image_path,
                filename=filename,
                extracted_text=extracted_text,
                medications=medications,
                doctor_name=doctor_name,
                prescription_date=prescription_date
            )
            
            return {
                "success": True,
                "prescription_id": prescription_id,
                "extracted_text": extracted_text,
                "medications": medications,
                "doctor_name": doctor_name,
                "prescription_date": prescription_date,
                "confidence_score": self._calculate_confidence_score(extracted_text, medications)
            }
            
        except Exception as e:
            print(f"[PrescriptionService] Processing failed: {e}")
            return {
                "success": False,
                "error": str(e)
            }

    async def add_manual_entry(
        self,
        user_id: str,
        disease: Optional[str],
        doctor_name: Optional[str],
        medicine: str,
        dosage_text: Optional[str],
        timing: Optional[List[str]],
        schedule: Optional[str] = "daily",
    ) -> Dict:
        """Create prescription and medication from manual input."""
        # Validate required fields with clear error messages
        if not user_id or not user_id.strip():
            raise ValueError("User ID is required and cannot be empty")
        if not medicine or not medicine.strip():
            raise ValueError("Medicine name is required and cannot be empty")
        
        user_id = user_id.strip()
        medicine = medicine.strip()
        # Ensure user exists
        await user_repository.get_or_create_user(user_id)
        # Build meds array for prescription
        med_entry = {
            "name": medicine.strip(),
            "dosage": (dosage_text or "").strip(),
            "frequency": (schedule or "daily").strip(),
            "instructions": "Manual entry",
            "confidence": 1.0,
        }
        # Save a prescription record with minimal info
        prescription_id = await self.save_prescription(
            user_id=user_id,
            image_path="",
            filename=f"manual_{datetime.utcnow().isoformat()}",
            extracted_text=f"disease={disease or ''}; doctor={doctor_name or ''}",
            medications=[med_entry],
            doctor_name=doctor_name,
            prescription_date=datetime.utcnow().strftime("%Y-%m-%d"),
        )
        # Create Medication document
        dosage_obj = self._parse_dosage(dosage_text or "") or MedicationDosage(amount=1.0, unit="unit")
        schedule_obj = self._frequency_to_schedule(schedule or "daily")
        if timing:
            if schedule_obj.frequency == MedicationFrequency.AS_NEEDED:
                schedule_obj.times = timing
            else:
                schedule_obj.times = timing
        medication_doc = await medication_repository.create_medication(
            user_id=user_id,
            name=medicine.strip(),
            dosage=dosage_obj,
            schedule=schedule_obj,
            instructions="Manual entry",
            prescribed_for=(disease or None),
            source_prescription_id=prescription_id,
        )
        
        # Schedule reminders for the medication
        try:
            await self._schedule_medication_reminders([medication_doc])
        except Exception as e:
            print(f"[PrescriptionService] Failed to schedule reminders: {e}")
        
        return {"prescription_id": prescription_id}


# Global instance
prescription_service = PrescriptionService()
