# MediAssist Notification Setup Guide

This guide explains how to set up Twilio voice calls and email notifications for your MediAssist system.

## Overview

MediAssist now supports three types of notifications:
1. **Local Voice Alarms** - Text-to-speech and sound alerts on the local machine
2. **Twilio Voice Calls** - Phone calls with automated voice messages
3. **Email Notifications** - HTML and text email reminders

## Environment Configuration

Create a `.env` file in your project root with the following variables:

```env
# Existing Configuration
GEMINI_API_KEY=your_gemini_api_key_here
MODEL_NAME=gemini-1.5-flash
DATABASE_URL=sqlite:///./mediassist.db
ALERT_WEBHOOK_URL=https://your-webhook-url.com/alerts

# Twilio Configuration (for voice calls)
TWILIO_ACCOUNT_SID=your_twilio_account_sid_here
TWILIO_AUTH_TOKEN=your_twilio_auth_token_here
TWILIO_PHONE_NUMBER=+1234567890

# Email Configuration (for email notifications)
SMTP_SERVER=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your_email@gmail.com
SMTP_PASSWORD=your_app_password_here
EMAIL_FROM=your_email@gmail.com

# Caregiver Alert Configuration (for emergency distress alerts)
CAREGIVER_EMAIL=caregiver@example.com
```

## Twilio Setup

### 1. Create a Twilio Account
- Go to [https://www.twilio.com](https://www.twilio.com)
- Sign up for a free account
- Verify your phone number

### 2. Get Your Credentials
- Go to your [Twilio Console](https://console.twilio.com/)
- Find your Account SID and Auth Token on the dashboard
- Purchase a phone number or use the trial number

### 3. Configure Environment Variables
```env
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=your_auth_token_here
TWILIO_PHONE_NUMBER=+1234567890
```

## Email Setup

### Gmail Configuration
1. **Enable 2-Factor Authentication** on your Google account
2. **Generate an App Password**:
   - Go to Google Account settings
   - Security → 2-Step Verification → App passwords
   - Generate a password for "Mail"
3. **Use the App Password** in your `.env` file

### Caregiver Emergency Email Alerts
The system automatically sends email alerts to caregivers when distress is detected:

- **Moderate Distress** (score 0.4-0.6): Standard alert email
- **High Distress** (score 0.6-0.8): Urgent alert email with "URGENT" subject
- **Critical Distress** (score ≥ 0.8): Critical emergency email with "CRITICAL EMERGENCY" subject

**Configuration:**
```env
CAREGIVER_EMAIL=caregiver@example.com
```

The caregiver will receive detailed emails with:
- User ID and timestamp
- Distress level and score
- Detected emotion/sentiment
- Original user message
- Recommended actions

**Note:** The email service must be properly configured (SMTP settings) for caregiver alerts to work.

### Other SMTP Providers
You can use any SMTP provider by adjusting these settings:

**Outlook/Hotmail:**
```env
SMTP_SERVER=smtp-mail.outlook.com
SMTP_PORT=587
```

**Yahoo:**
```env
SMTP_SERVER=smtp.mail.yahoo.com
SMTP_PORT=587
```

**Custom SMTP:**
```env
SMTP_SERVER=your-smtp-server.com
SMTP_PORT=587
```

## API Usage

### 1. Setup User Notifications
```bash
curl -X POST "http://localhost:8000/api/notifications/setup-user" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user123",
    "phone_number": "+1234567890",
    "email_address": "user@example.com",
    "enable_local_voice": true,
    "enable_twilio_calls": true,
    "enable_email": true,
    "enable_sound_alarm": true
  }'
```

### 2. Send a Reminder
```bash
curl -X POST "http://localhost:8000/api/notifications/send-reminder" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user123",
    "reminder_text": "Take your morning medication",
    "reminder_time": "08:00 AM",
    "user_name": "John"
  }'
```

### 3. Test All Services
```bash
curl -X POST "http://localhost:8000/api/notifications/test-services" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user123",
    "test_phone": "+1234567890",
    "test_email": "user@example.com"
  }'
```

### 4. Check Service Status
```bash
curl "http://localhost:8000/api/notifications/status"
```

## Features

### Local Voice Alarms
- Uses `pyttsx3` for text-to-speech
- Plays alarm sounds using `pygame`
- Works offline
- Configurable voice speed and volume

### Twilio Voice Calls
- Makes actual phone calls
- Uses TwiML for voice message generation
- Slow, clear speech optimized for elderly users
- Repeats the message for clarity
- Returns call status and duration

### Email Notifications
- Beautiful HTML email templates
- Fallback to plain text
- Personalized with user names
- Professional styling with medication icons
- Mobile-responsive design
- **Emergency Distress Alerts**: Automatic caregiver email alerts for detected distress
  - Color-coded by urgency (Red for Critical/High, Yellow for Moderate)
  - Includes detailed distress analysis and user message
  - Actionable recommendations for caregivers

## Integration with Existing System

The enhanced reminder service integrates seamlessly with your existing reminder system:

1. **ReminderAgent** now uses the enhanced service
2. **Voice Alarm Service** continues to work as before
3. **New notification methods** are added alongside existing ones
4. **Backward compatibility** is maintained

## Troubleshooting

### Twilio Issues
- Verify your Account SID and Auth Token
- Ensure your Twilio phone number is active
- Check your Twilio account balance
- Verify the recipient phone number format (+1234567890)

### Email Issues
- For Gmail: Use App Password, not regular password
- Check SMTP settings match your provider
- Verify firewall/network allows SMTP connections
- Test with a simple email client first

### Local Voice Issues
- Install required packages: `pip install pyttsx3 pygame`
- Check audio drivers on your system
- Test with: `python -c "from app.services.voice_alarm_service import voice_alarm; voice_alarm.test_voice_system()"`

## Security Notes

- Never commit your `.env` file to version control
- Use App Passwords for email, not regular passwords
- Keep your Twilio credentials secure
- Consider using environment-specific configurations for production

## Cost Considerations

### Twilio
- Trial account: Free calls to verified numbers
- Pay-as-you-go: ~$0.02-0.05 per minute for voice calls
- Consider call duration limits for cost control

### Email
- Most email providers offer free SMTP
- Gmail: Free up to 500 emails/day
- Consider rate limiting for bulk notifications

## Support

For issues with:
- **Twilio**: Check [Twilio Documentation](https://www.twilio.com/docs)
- **Email**: Verify SMTP settings with your provider
- **Local Voice**: Check audio system and Python packages
