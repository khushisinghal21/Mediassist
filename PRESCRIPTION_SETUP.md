# MediAssist Prescription Upload Setup Guide

## Overview

MediAssist now includes a comprehensive prescription upload system that allows users to:
- Upload prescription images (JPG, PNG)
- Extract text using OCR (Optical Character Recognition)
- Parse medication information automatically
- Store prescriptions with confidence scores
- View and manage prescription history

## Features

### 🏥 **Prescription Upload**
- **Drag & Drop Interface**: Easy file upload with visual feedback
- **Multiple Formats**: Supports JPG, JPEG, and PNG images
- **File Size Limit**: Maximum 10MB per image
- **Real-time Processing**: Immediate OCR and medication extraction

### 📊 **Smart Processing**
- **OCR Text Extraction**: Uses Tesseract for text recognition
- **Medication Parsing**: Automatically identifies medications, dosages, and frequencies
- **Doctor Information**: Extracts doctor names and prescription dates
- **Confidence Scoring**: Provides accuracy scores for extracted information

### 📱 **User Interface**
- **Web-based Upload**: Accessible at `/prescriptions.html`
- **Statistics Dashboard**: View upload history and processing rates
- **Prescription Management**: View, reprocess, and delete prescriptions
- **Mobile-friendly**: Responsive design for all devices

## Installation Requirements

### 1. Python Dependencies
All required Python packages are included in `requirements.txt`:
```bash
pip install -r requirements.txt
```

### 2. Tesseract OCR Installation

#### macOS (using Homebrew)
```bash
# Install Tesseract
brew install tesseract

# Verify installation
tesseract --version
```

#### Ubuntu/Debian
```bash
# Install Tesseract
sudo apt-get update
sudo apt-get install tesseract-ocr

# Install additional language packs (optional)
sudo apt-get install tesseract-ocr-eng
```

#### Windows
1. Download Tesseract installer from: https://github.com/UB-Mannheim/tesseract/wiki
2. Install to default location: `C:\Program Files\Tesseract-OCR\`
3. Add to PATH environment variable

#### Docker (Alternative)
If you prefer using Docker:
```bash
# Run with Tesseract pre-installed
docker run -p 8000:8000 -v $(pwd):/app mediassist:latest
```

## Configuration

### 1. Tesseract Path Configuration

The system will automatically detect Tesseract in common locations. If Tesseract is installed in a custom location, update the path in `app/services/prescription_service.py`:

```python
# For custom Tesseract installation
pytesseract.pytesseract.tesseract_cmd = '/path/to/tesseract'
```

### 2. File Storage

Prescription images are stored in:
```
app/static/uploads/prescriptions/
```

Ensure this directory has write permissions:
```bash
mkdir -p app/static/uploads/prescriptions
chmod 755 app/static/uploads/prescriptions
```

## API Endpoints

### Upload Prescription
```http
POST /api/prescriptions/upload/{user_id}
Content-Type: multipart/form-data

file: [image file]
```

**Response:**
```json
{
  "success": true,
  "prescription_id": "uuid",
  "extracted_text": "OCR extracted text...",
  "medications": [
    {
      "name": "Aspirin",
      "dosage": "100mg",
      "frequency": "once daily",
      "instructions": "Take with food"
    }
  ],
  "doctor_name": "Dr. Smith",
  "prescription_date": "01/15/2024",
  "confidence_score": 0.85
}
```

### Get User Prescriptions
```http
GET /api/prescriptions/user/{user_id}
```

### Get Prescription Statistics
```http
GET /api/prescriptions/stats/{user_id}
```

### View Prescription Image
```http
GET /api/prescriptions/{prescription_id}/image?user_id={user_id}
```

### Delete Prescription
```http
DELETE /api/prescriptions/{prescription_id}?user_id={user_id}
```

### Reprocess Prescription
```http
POST /api/prescriptions/{prescription_id}/reprocess?user_id={user_id}
```

## Usage Examples

### 1. Web Interface

1. **Access the upload page**: Navigate to `http://localhost:8000/prescriptions.html`
2. **Enter User ID**: Set your user identifier
3. **Upload Image**: Drag and drop or click to select prescription image
4. **View Results**: See extracted medications and confidence scores
5. **Manage Prescriptions**: View history, reprocess, or delete prescriptions

### 2. API Usage

#### Python Example
```python
import requests

# Upload prescription
with open('prescription.jpg', 'rb') as f:
    files = {'file': f}
    response = requests.post(
        'http://localhost:8000/api/prescriptions/upload/alice',
        files=files
    )

result = response.json()
print(f"Medications found: {len(result['medications'])}")
```

#### cURL Example
```bash
# Upload prescription
curl -X POST "http://localhost:8000/api/prescriptions/upload/alice" \
     -F "file=@prescription.jpg"

# Get user prescriptions
curl "http://localhost:8000/api/prescriptions/user/alice"

# Get statistics
curl "http://localhost:8000/api/prescriptions/stats/alice"
```

## Testing

### Run Test Suite
```bash
python test_prescription_upload.py
```

### Test Results
The test suite verifies:
- ✅ Server connectivity
- ✅ Image upload functionality
- ✅ OCR text extraction
- ✅ Medication parsing
- ✅ Database storage
- ✅ API endpoints
- ✅ File cleanup

## Troubleshooting

### Common Issues

#### 1. "Tesseract not found" Error
**Solution**: Install Tesseract OCR following the installation guide above.

#### 2. Low Confidence Scores
**Causes**:
- Poor image quality
- Handwritten prescriptions
- Unusual fonts or layouts

**Solutions**:
- Use high-resolution images
- Ensure good lighting when photographing
- Try reprocessing with different OCR settings

#### 3. No Medications Extracted
**Causes**:
- OCR failed to read text
- Unrecognized medication formats
- Non-English prescriptions

**Solutions**:
- Check extracted text in the web interface
- Manually verify OCR accuracy
- Use clear, well-lit images

#### 4. File Upload Errors
**Causes**:
- File too large (>10MB)
- Unsupported format
- Permission issues

**Solutions**:
- Compress images if needed
- Use JPG or PNG formats
- Check directory permissions

### Debug Mode

Enable debug logging by setting environment variable:
```bash
export MEDIASSIST_DEBUG=true
```

### Performance Optimization

#### For Better OCR Results:
1. **Image Preprocessing**: The system automatically applies:
   - Grayscale conversion
   - Noise reduction
   - Adaptive thresholding
   - Morphological operations

2. **Manual Optimization**:
   - Use high contrast images
   - Ensure text is horizontal
   - Avoid shadows and reflections
   - Use consistent lighting

## Security Considerations

### Data Privacy
- Prescription images are stored locally
- No external OCR services used
- User data remains on your server

### File Security
- File type validation
- Size limits enforced
- Secure file naming (UUIDs)
- User isolation (files tied to user_id)

### Access Control
- User-specific prescription access
- No cross-user data leakage
- Secure file serving

## Future Enhancements

### Planned Features
- **Batch Upload**: Multiple prescriptions at once
- **Advanced OCR**: Support for handwritten prescriptions
- **Medication Database**: Integration with drug databases
- **Reminder Integration**: Automatic reminder creation from prescriptions
- **PDF Support**: Direct PDF prescription processing
- **Multi-language**: Support for non-English prescriptions

### Integration Opportunities
- **EHR Systems**: Connect with electronic health records
- **Pharmacy APIs**: Verify medications with pharmacy systems
- **Insurance**: Check coverage and costs
- **Family Notifications**: Share prescription updates with family

## Support

For issues or questions:
1. Check the troubleshooting section above
2. Review server logs for error messages
3. Test with the provided test suite
4. Verify Tesseract installation and configuration

## Contributing

To contribute to the prescription upload system:
1. Follow the existing code structure
2. Add tests for new features
3. Update documentation
4. Ensure backward compatibility
