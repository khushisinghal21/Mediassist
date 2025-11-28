"""
Caregiver Alert Service for MediAssist
Sends alerts to caregivers when distress is detected based on sentiment analysis.
"""

import os
import tempfile
from typing import Optional
from datetime import datetime
from pathlib import Path
from app.services.email_service import EmailService
from app.config import get_settings

# Import TTS for voice note generation
try:
    from gtts import gTTS
    GTTS_AVAILABLE = True
except ImportError:
    GTTS_AVAILABLE = False
    print("[CaregiverAlert] gTTS not available - voice notes will be disabled")


class CaregiverAlertService:
    """Service for sending alerts to caregivers when distress is detected."""
    
    def __init__(self):
        self.settings = get_settings()
        self.email_service = EmailService()
        self.caregiver_email = os.getenv("CAREGIVER_EMAIL")
        # Create temp directory for voice notes
        self.temp_dir = Path(tempfile.gettempdir()) / "mediassist_voice_notes"
        self.temp_dir.mkdir(exist_ok=True)
    
    def is_configured(self) -> bool:
        """Check if caregiver alert service is properly configured."""
        return self.caregiver_email is not None and self.email_service.is_available()
    
    async def send_distress_alert(
        self,
        user_id: str,
        text: str,
        sentiment_label: str,
        sentiment_confidence: float,
        distress_score: float,
        distress_level: str
    ) -> dict:
        """
        Send distress alert to caregiver.
        
        Args:
            user_id: User identifier
            text: Original user message
            sentiment_label: Detected sentiment (e.g., 'sad')
            sentiment_confidence: Confidence score for sentiment
            distress_score: Calculated distress score
            distress_level: Distress level (e.g., 'High', 'Moderate')
        
        Returns:
            dict: Result of alert sending attempt
        """
        if not self.is_configured():
            print("[CaregiverAlert] Service not configured. Set CAREGIVER_EMAIL in .env")
            return {
                "success": False,
                "error": "Caregiver alert service not configured",
                "message": "Please set CAREGIVER_EMAIL in your .env file"
            }
        
        try:
            # Create alert message with urgency level based on distress level
            if distress_level == "Critical":
                subject = f"🚨🚨 CRITICAL EMERGENCY: Immediate Attention Required - {user_id}"
            elif distress_level == "High":
                subject = f"🚨 URGENT: High Distress Alert - {user_id}"
            else:
                subject = f"🚨 MediAssist Alert: Distress Detected for {user_id}"
            
            # Create HTML email body
            html_body = self._create_alert_html(
                user_id=user_id,
                text=text,
                sentiment_label=sentiment_label,
                sentiment_confidence=sentiment_confidence,
                distress_score=distress_score,
                distress_level=distress_level
            )
            
            # Create plain text body
            text_body = self._create_alert_text(
                user_id=user_id,
                text=text,
                sentiment_label=sentiment_label,
                sentiment_confidence=sentiment_confidence,
                distress_score=distress_score,
                distress_level=distress_level
            )
            
            # Generate voice note (audio file)
            voice_note_path = None
            attachments = []
            try:
                voice_note_path = self._generate_voice_note(
                    user_id=user_id,
                    text=text,
                    distress_level=distress_level,
                    sentiment_label=sentiment_label
                )
                if voice_note_path and os.path.exists(voice_note_path):
                    attachments.append(voice_note_path)
                    print(f"[CaregiverAlert] ✅ Voice note generated: {voice_note_path}")
            except Exception as e:
                print(f"[CaregiverAlert] ⚠️ Failed to generate voice note: {e}")
                # Continue without voice note if generation fails
            
            # Send email with text message and voice note attachment
            result = self.email_service.send_email(
                to_email=self.caregiver_email,
                subject=subject,
                html_content=html_body,
                text_content=text_body,
                attachments=attachments if attachments else None
            )
            
            # Clean up temporary voice note file after sending
            if voice_note_path and os.path.exists(voice_note_path):
                try:
                    os.unlink(voice_note_path)
                    print(f"[CaregiverAlert] Cleaned up temporary voice note file")
                except Exception as e:
                    print(f"[CaregiverAlert] Failed to clean up voice note: {e}")
            
            if result.get("success", False):
                print(f"[CaregiverAlert] ✅ Alert sent to caregiver: {self.caregiver_email}")
                return {
                    "success": True,
                    "caregiver_email": self.caregiver_email,
                    "sent_at": datetime.now().isoformat(),
                    "distress_level": distress_level
                }
            else:
                print(f"[CaregiverAlert] ❌ Failed to send alert: {result.get('error', 'Unknown error')}")
                return {
                    "success": False,
                    "error": result.get("error", "Unknown error")
                }
                
        except Exception as e:
            print(f"[CaregiverAlert] ❌ Error sending alert: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def _create_alert_html(self, user_id: str, text: str, sentiment_label: str,
                          sentiment_confidence: float, distress_score: float,
                          distress_level: str) -> str:
        """Create HTML email body for alert."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # Determine alert color based on distress level
        if distress_level in ['Critical', 'High']:
            alert_color = "#dc3545"  # Red
            urgency = "URGENT"
        elif distress_level == 'Moderate':
            alert_color = "#ffc107"  # Yellow
            urgency = "MODERATE"
        else:
            alert_color = "#17a2b8"  # Blue
            urgency = "LOW"
        
        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>MediAssist Distress Alert</title>
            <style>
                body {{
                    font-family: Arial, sans-serif;
                    line-height: 1.6;
                    color: #333;
                    max-width: 600px;
                    margin: 0 auto;
                    padding: 20px;
                    background-color: #f4f4f4;
                }}
                .container {{
                    background-color: white;
                    padding: 30px;
                    border-radius: 10px;
                    box-shadow: 0 0 10px rgba(0,0,0,0.1);
                }}
                .header {{
                    background-color: {alert_color};
                    color: white;
                    padding: 20px;
                    text-align: center;
                    border-radius: 10px 10px 0 0;
                    margin: -30px -30px 20px -30px;
                }}
                .header h1 {{
                    margin: 0;
                    font-size: 24px;
                }}
                .alert-box {{
                    background-color: #fff3cd;
                    border: 2px solid {alert_color};
                    border-radius: 8px;
                    padding: 20px;
                    margin: 20px 0;
                }}
                .info-row {{
                    margin: 10px 0;
                    padding: 10px;
                    background-color: #f8f9fa;
                    border-radius: 5px;
                }}
                .label {{
                    font-weight: bold;
                    color: #495057;
                }}
                .value {{
                    color: #212529;
                }}
                .user-message {{
                    background-color: #e9ecef;
                    padding: 15px;
                    border-left: 4px solid {alert_color};
                    border-radius: 5px;
                    margin: 15px 0;
                    font-style: italic;
                }}
                .footer {{
                    margin-top: 30px;
                    padding-top: 20px;
                    border-top: 1px solid #dee2e6;
                    text-align: center;
                    color: #6c757d;
                    font-size: 12px;
                }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>🚨 {urgency} ALERT</h1>
                </div>
                
                <div class="alert-box">
                    <h2>Distress Detected</h2>
                    <p>The MediAssist system has detected emotional distress in a user message.</p>
                </div>
                
                <div class="info-row">
                    <span class="label">User ID:</span>
                    <span class="value">{user_id}</span>
                </div>
                
                <div class="info-row">
                    <span class="label">Distress Level:</span>
                    <span class="value"><strong>{distress_level}</strong> (Score: {distress_score:.2f})</span>
                </div>
                
                <div class="info-row">
                    <span class="label">Detected Sentiment:</span>
                    <span class="value"><strong>{sentiment_label.title()}</strong> (Confidence: {sentiment_confidence:.1%})</span>
                </div>
                
                <div class="info-row">
                    <span class="label">Timestamp:</span>
                    <span class="value">{timestamp}</span>
                </div>
                
                <div class="user-message">
                    <strong>User Message:</strong><br>
                    "{text}"
                </div>
                
                <div style="background-color: #d1ecf1; padding: 15px; border-radius: 5px; margin: 20px 0;">
                    <strong>Recommended Action:</strong><br>
                    {'<strong style="color: #dc3545; font-size: 16px;">IMMEDIATE ACTION REQUIRED:</strong> Please check on the user immediately or contact emergency services if necessary.' if distress_level == 'Critical' else ('<strong style="color: #dc3545;">URGENT:</strong> Please check on the user immediately. The sentiment analysis indicates high distress.' if distress_level == 'High' else f'Please check on the user. The sentiment analysis indicates {sentiment_label} with {sentiment_confidence:.1%} confidence, which has triggered a {distress_level.lower()} level distress alert.')}
                </div>
                
                <div style="background-color: #e7f3ff; padding: 15px; border-radius: 5px; margin: 20px 0; border-left: 4px solid #2196F3;">
                    <strong>📎 Voice Note Attached:</strong><br>
                    A voice recording of this alert is attached to this email. You can listen to it for a spoken version of the alert message.
                </div>
                
                <div class="footer">
                    <p>This is an automated alert from MediAssist AI Care System</p>
                    <p>Generated at {timestamp}</p>
                </div>
            </div>
        </body>
        </html>
        """
        return html
    
    def _create_alert_text(self, user_id: str, text: str, sentiment_label: str,
                          sentiment_confidence: float, distress_score: float,
                          distress_level: str) -> str:
        """Create plain text email body for alert."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # Create urgency prefix based on distress level
        if distress_level == "Critical":
            urgency_prefix = "🚨🚨 CRITICAL EMERGENCY - IMMEDIATE ACTION REQUIRED 🚨🚨"
            action_text = "IMMEDIATE ACTION REQUIRED: Please check on the user immediately or contact emergency services if necessary."
        elif distress_level == "High":
            urgency_prefix = "🚨 URGENT ALERT - IMMEDIATE ATTENTION NEEDED 🚨"
            action_text = "URGENT: Please check on the user immediately. The sentiment analysis indicates high distress."
        else:
            urgency_prefix = "🚨 MEDIASSIST DISTRESS ALERT"
            action_text = f"Please check on the user. The sentiment analysis indicates {sentiment_label} with {sentiment_confidence:.1%} confidence, which has triggered a {distress_level.lower()} level distress alert."
        
        text_body = f"""
{urgency_prefix}

User ID: {user_id}
Distress Level: {distress_level} (Score: {distress_score:.2f})
Detected Sentiment: {sentiment_label.title()} (Confidence: {sentiment_confidence:.1%})
Timestamp: {timestamp}

User Message:
"{text}"

Recommended Action:
{action_text}

---
This is an automated alert from MediAssist AI Care System
Generated at {timestamp}

📎 A voice note recording of this alert is attached to this email.
        """
        return text_body.strip()
    
    def _generate_voice_note(
        self,
        user_id: str,
        text: str,
        distress_level: str,
        sentiment_label: str
    ) -> Optional[str]:
        """
        Generate a voice note (audio file) from the distress alert message.
        
        Args:
            user_id: User identifier
            text: Original user message
            distress_level: Distress level
            sentiment_label: Detected sentiment
            
        Returns:
            Path to the generated audio file, or None if generation fails
        """
        if not GTTS_AVAILABLE:
            print("[CaregiverAlert] gTTS not available - skipping voice note generation")
            return None
        
        try:
            # Create the voice message text
            timestamp = datetime.now().strftime("%Y-%m-%d at %I:%M %p")
            
            if distress_level == "Critical":
                voice_text = (
                    f"CRITICAL EMERGENCY ALERT. "
                    f"Distress detected for user {user_id} on {timestamp}. "
                    f"The user's message was: {text}. "
                    f"Detected emotion: {sentiment_label}. "
                    f"This is a CRITICAL emergency requiring immediate attention. "
                    f"Please check on the user immediately or contact emergency services."
                )
            elif distress_level == "High":
                voice_text = (
                    f"URGENT DISTRESS ALERT. "
                    f"High distress detected for user {user_id} on {timestamp}. "
                    f"The user's message was: {text}. "
                    f"Detected emotion: {sentiment_label}. "
                    f"This requires urgent attention. Please check on the user immediately."
                )
            else:
                voice_text = (
                    f"Distress Alert. "
                    f"Moderate distress detected for user {user_id} on {timestamp}. "
                    f"The user's message was: {text}. "
                    f"Detected emotion: {sentiment_label}. "
                    f"Please check on the user when possible."
                )
            
            # Generate unique filename
            timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"distress_alert_{user_id}_{timestamp_str}.mp3"
            file_path = self.temp_dir / filename
            
            # Generate TTS audio
            tts = gTTS(text=voice_text, lang='en', slow=False)
            tts.save(str(file_path))
            
            print(f"[CaregiverAlert] Voice note generated: {file_path}")
            return str(file_path)
            
        except Exception as e:
            print(f"[CaregiverAlert] Error generating voice note: {e}")
            return None

