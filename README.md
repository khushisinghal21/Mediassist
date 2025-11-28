## MediAssist – Multi‑Agent Elderly Medical Assistant (GenAI‑ready)

FastAPI service that orchestrates multiple lightweight agents for elderly care: Reminder, Health Monitor, Companion, Knowledge, Alert, and Family Connect. A simple rule‑based intent router is provided; you can swap it with an LLM later.

### Quickstart

1. Create a virtualenv and install deps:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

2. Run the server:

```bash
uvicorn app.main:app --reload
```

3. Try the API:

```bash
curl -X POST http://localhost:8000/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"user_id":"alice","message":"please remind me to take my medication"}'
```

Optional: enable LLM routing and answers (Gemini):

```bash
export GEMINI_API_KEY=AIzaSyBPm_nKCrqyQ66KEH4LKsedt9OsjzQRlV0
export MODEL_NAME=gemini-1.5-flash
```

List and create reminders:

```bash
curl -X POST http://localhost:8000/api/reminders \
  -H 'Content-Type: application/json' \
  -d '{"user_id":"alice","text":"blood pressure pill","time":"08:00"}'

curl http://localhost:8000/api/reminders/alice
```

### Prescription Upload Feature

Upload and process prescription images with OCR:

```bash
# Install Tesseract OCR (required)
brew install tesseract  # macOS
# or
sudo apt-get install tesseract-ocr  # Ubuntu/Debian

# Upload prescription via API
curl -X POST "http://localhost:8000/api/prescriptions/upload/alice" \
     -F "file=@prescription.jpg"

# View uploaded prescriptions
curl "http://localhost:8000/api/prescriptions/user/alice"
```

**Web Interface**: http://localhost:8000/prescriptions.html

### MongoDB Database

MediAssist now supports MongoDB for better scalability and data management:

```bash
# Install MongoDB (macOS)
brew install mongodb-community

# Start MongoDB
brew services start mongodb/brew/mongodb-community

# Configure environment variables in .env
MONGODB_URL=mongodb://localhost:27017
MONGODB_DATABASE=mediassist

# Test MongoDB setup
python test_mongodb_setup.py

# Migrate from SQLite to MongoDB
python migrate_to_mongodb.py --create-samples
```

**MongoDB Features**:
- User management with profiles and preferences
- Prescription storage with OCR results
- Medication tracking and scheduling
- Reminder system with status tracking
- Automatic data migration from SQLite

### Structure

```
app/
  main.py                 # FastAPI app and wiring
  routers/chat.py         # Chat endpoint
  services/
    orchestrator.py       # Intent routing + delegation
    reminder_agent.py     # Medication / schedule stubs
    health_monitor_agent.py
    companion_agent.py
    knowledge_agent.py
    alert_agent.py
    family_connect_agent.py
  config.py                # settings from env
  db.py                    # SQLite init
  repositories/reminders.py
  llm_client.py            # Gemini wrapper (fails open if no key)
```

### Enhanced Notification Features

MediAssist now includes comprehensive notification capabilities:

#### 🎯 Multi-Channel Reminders
- **Local Voice Alarms**: Text-to-speech and sound alerts on the local machine
- **Twilio Voice Calls**: Phone calls with automated voice messages  
- **Email Notifications**: Beautiful HTML and text email reminders

#### 🔧 Quick Setup

1. **Configure Environment Variables** (create `.env` file):
```env
# Twilio (for voice calls)
TWILIO_ACCOUNT_SID=your_account_sid
TWILIO_AUTH_TOKEN=your_auth_token  
TWILIO_PHONE_NUMBER=+1234567890

# Email (for notifications)
SMTP_SERVER=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your_email@gmail.com
SMTP_PASSWORD=your_app_password
EMAIL_FROM=your_email@gmail.com
```

2. **Test All Services**:
```bash
python test_notifications.py
```

3. **Use Enhanced Reminders**:
```bash
# Setup user notifications
curl -X POST "http://localhost:8000/api/notifications/setup-user" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user123",
    "phone_number": "+1234567890", 
    "email_address": "user@example.com",
    "enable_twilio_calls": true,
    "enable_email": true
  }'

# Send comprehensive reminder
curl -X POST "http://localhost:8000/api/notifications/send-reminder" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user123",
    "reminder_text": "Take your morning medication",
    "reminder_time": "08:00 AM",
    "user_name": "John"
  }'
```

#### 📚 Documentation
- See `NOTIFICATION_SETUP.md` for detailed setup instructions
- Check API documentation at `http://localhost:8000/docs` for all endpoints

### Roadmap
- Replace rule intents with LLM‑based router (OpenAI/Groq).
- Add RAG for `KnowledgeAgent` using trusted sources.
- ✅ ~~Integrate SMS/voice (Twilio) in `AlertAgent`~~ - **COMPLETED**
- Persist reminders and logs in SQLite/Postgres.
- Add voice I/O (WebRTC) and caregiver portal.
- Add SMS notifications via Twilio
- Implement notification scheduling and recurrence


