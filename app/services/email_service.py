"""
Email Service for MediAssist
Provides email notification functionality for medication reminders.
"""

import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from typing import Optional, List
from jinja2 import Template
from app.config import get_settings


class EmailService:
    """Service for sending email notifications for medication reminders."""
    
    def __init__(self):
        self.settings = get_settings()
        self.smtp_server = None
        self._initialize_smtp()
    
    def _initialize_smtp(self):
        """Initialize SMTP connection."""
        if not self._is_configured():
            print("[EmailService] Email configuration incomplete. Email notifications will be disabled.")
            return
        
        try:
            self.smtp_server = smtplib.SMTP(self.settings.smtp_server, self.settings.smtp_port)
            self.smtp_server.starttls()  # Enable TLS encryption
            self.smtp_server.login(self.settings.smtp_username, self.settings.smtp_password)
            print("[EmailService] SMTP connection initialized successfully")
        except Exception as e:
            print(f"[EmailService] Failed to initialize SMTP connection: {e}")
            self.smtp_server = None
    
    def _is_configured(self) -> bool:
        """Check if email service is properly configured."""
        return all([
            self.settings.smtp_server,
            self.settings.smtp_username,
            self.settings.smtp_password,
            self.settings.email_from
        ])
    
    def is_available(self) -> bool:
        """Check if email service is available."""
        return self.smtp_server is not None and self._is_configured()
    
    def _create_reminder_template(self) -> Template:
        """Create HTML template for reminder emails."""
        template_html = """
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>MediAssist Reminder</title>
            <style>
                body {
                    font-family: Arial, sans-serif;
                    line-height: 1.6;
                    color: #333;
                    max-width: 600px;
                    margin: 0 auto;
                    padding: 20px;
                    background-color: #f4f4f4;
                }
                .container {
                    background-color: white;
                    padding: 30px;
                    border-radius: 10px;
                    box-shadow: 0 0 10px rgba(0,0,0,0.1);
                }
                .header {
                    background-color: #2c5aa0;
                    color: white;
                    padding: 20px;
                    text-align: center;
                    border-radius: 10px 10px 0 0;
                    margin: -30px -30px 20px -30px;
                }
                .header h1 {
                    margin: 0;
                    font-size: 24px;
                }
                .reminder-box {
                    background-color: #fff3cd;
                    border: 1px solid #ffeaa7;
                    border-radius: 8px;
                    padding: 20px;
                    margin: 20px 0;
                    border-left: 5px solid #f39c12;
                }
                .reminder-text {
                    font-size: 18px;
                    font-weight: bold;
                    color: #856404;
                    margin-bottom: 10px;
                }
                .reminder-time {
                    font-size: 16px;
                    color: #6c757d;
                }
                .footer {
                    margin-top: 30px;
                    padding-top: 20px;
                    border-top: 1px solid #eee;
                    text-align: center;
                    color: #666;
                    font-size: 14px;
                }
                .medication-icon {
                    font-size: 48px;
                    color: #2c5aa0;
                    text-align: center;
                    margin: 20px 0;
                }
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>💊 MediAssist Reminder</h1>
                </div>
                
                <div class="medication-icon">💊</div>
                
                <div class="reminder-box">
                    <div class="reminder-text">{{ reminder_message }}</div>
                    <div class="reminder-time">⏰ Scheduled for: {{ reminder_time }}</div>
                </div>
                
                <p>This is an automated reminder from your MediAssist system to help you stay on track with your medication schedule.</p>
                
                <p><strong>Important:</strong> Please take your medication as prescribed by your healthcare provider. If you have any questions or concerns, consult your doctor.</p>
                
                <div class="footer">
                    <p>Sent by MediAssist - Your Personal Health Companion</p>
                    <p>This is an automated message. Please do not reply to this email.</p>
                </div>
            </div>
        </body>
        </html>
        """
        return Template(template_html)
    
    def _create_simple_template(self) -> Template:
        """Create simple text template for reminder emails."""
        template_text = """
MediAssist Reminder
==================

Hello,

This is a reminder from your MediAssist system:

{{ reminder_message }}

Scheduled for: {{ reminder_time }}

Please take your medication as prescribed by your healthcare provider.

Best regards,
MediAssist Team

---
This is an automated message. Please do not reply to this email.
        """
        return Template(template_text)
    
    def send_reminder_email(
        self, 
        to_email: str, 
        reminder_message: str, 
        reminder_time: str,
        user_name: Optional[str] = None,
        use_html: bool = True
    ) -> dict:
        """
        Send a reminder email.
        
        Args:
            to_email: Recipient email address
            reminder_message: The reminder message
            reminder_time: Time of the reminder
            user_name: Optional user name for personalization
            use_html: Whether to send HTML email (default True)
            
        Returns:
            dict: Send result with success status and message
        """
        if not self.is_available():
            return {
                "success": False,
                "error": "Email service not available or not configured",
                "message_id": None
            }
        
        try:
            # Create message
            msg = MIMEMultipart('alternative')
            msg['From'] = self.settings.email_from
            msg['To'] = to_email
            msg['Subject'] = f"💊 MediAssist Reminder - {reminder_time}"
            
            # Create content
            if use_html:
                html_template = self._create_reminder_template()
                html_content = html_template.render(
                    reminder_message=reminder_message,
                    reminder_time=reminder_time,
                    user_name=user_name or "User"
                )
                html_part = MIMEText(html_content, 'html')
                msg.attach(html_part)
            
            # Always include plain text version
            text_template = self._create_simple_template()
            text_content = text_template.render(
                reminder_message=reminder_message,
                reminder_time=reminder_time,
                user_name=user_name or "User"
            )
            text_part = MIMEText(text_content, 'plain')
            msg.attach(text_part)
            
            # Send email
            self.smtp_server.send_message(msg)
            
            print(f"[EmailService] Reminder email sent successfully to {to_email}")
            
            return {
                "success": True,
                "message_id": f"reminder_{reminder_time}",
                "error": None
            }
            
        except Exception as e:
            print(f"[EmailService] Failed to send reminder email: {e}")
            return {
                "success": False,
                "error": str(e),
                "message_id": None
            }
    
    def send_bulk_reminders(
        self, 
        reminders: List[dict],
        use_html: bool = True
    ) -> dict:
        """
        Send multiple reminder emails.
        
        Args:
            reminders: List of reminder dictionaries with keys: to_email, message, time, user_name
            use_html: Whether to send HTML emails
            
        Returns:
            dict: Results with success count and any errors
        """
        if not self.is_available():
            return {
                "success": False,
                "error": "Email service not available",
                "sent_count": 0,
                "failed_count": len(reminders)
            }
        
        sent_count = 0
        failed_count = 0
        errors = []
        
        for reminder in reminders:
            result = self.send_reminder_email(
                to_email=reminder.get('to_email'),
                reminder_message=reminder.get('message'),
                reminder_time=reminder.get('time'),
                user_name=reminder.get('user_name'),
                use_html=use_html
            )
            
            if result['success']:
                sent_count += 1
            else:
                failed_count += 1
                errors.append(f"{reminder.get('to_email')}: {result['error']}")
        
        return {
            "success": sent_count > 0,
            "sent_count": sent_count,
            "failed_count": failed_count,
            "errors": errors
        }
    
    def send_email(
        self,
        to_email: str,
        subject: str,
        html_content: Optional[str] = None,
        text_content: Optional[str] = None,
        attachments: Optional[List[str]] = None
    ) -> dict:
        """
        Send a generic email with HTML and/or text content and optional attachments.
        
        Args:
            to_email: Recipient email address
            subject: Email subject
            html_content: Optional HTML content
            text_content: Optional plain text content
            attachments: Optional list of file paths to attach
            
        Returns:
            dict: Send result with success status
        """
        if not self.is_available():
            return {
                "success": False,
                "error": "Email service not available or not configured"
            }
        
        try:
            # Use 'mixed' subtype if we have attachments, 'alternative' otherwise
            if attachments:
                msg = MIMEMultipart('mixed')
            else:
                msg = MIMEMultipart('alternative')
            
            msg['From'] = self.settings.email_from
            msg['To'] = to_email
            msg['Subject'] = subject
            
            # Create alternative part for text/html content
            if html_content or text_content:
                alt_part = MIMEMultipart('alternative')
                
                # Add text content if provided
                if text_content:
                    text_part = MIMEText(text_content, 'plain')
                    alt_part.attach(text_part)
                
                # Add HTML content if provided
                if html_content:
                    html_part = MIMEText(html_content, 'html')
                    alt_part.attach(html_part)
                
                msg.attach(alt_part)
            else:
                # If no content provided, add a simple text message
                text_part = MIMEText("No content provided.", 'plain')
                msg.attach(text_part)
            
            # Add attachments if provided
            if attachments:
                for file_path in attachments:
                    if os.path.exists(file_path):
                        try:
                            with open(file_path, 'rb') as f:
                                attachment = MIMEBase('application', 'octet-stream')
                                attachment.set_payload(f.read())
                                encoders.encode_base64(attachment)
                                
                                # Get filename from path
                                filename = os.path.basename(file_path)
                                attachment.add_header(
                                    'Content-Disposition',
                                    f'attachment; filename= {filename}'
                                )
                                msg.attach(attachment)
                                print(f"[EmailService] Attached file: {filename}")
                        except Exception as e:
                            print(f"[EmailService] Failed to attach {file_path}: {e}")
                    else:
                        print(f"[EmailService] Attachment file not found: {file_path}")
            
            # Send email
            self.smtp_server.send_message(msg)
            
            print(f"[EmailService] Email sent successfully to {to_email}")
            
            return {
                "success": True,
                "error": None
            }
            
        except Exception as e:
            print(f"[EmailService] Failed to send email: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def send_test_email(self, to_email: str) -> dict:
        """Send a test email to verify the email service."""
        test_message = "This is a test email from your MediAssist system. Your email notification service is working correctly!"
        test_time = "Test - Now"
        
        return self.send_reminder_email(
            to_email=to_email,
            reminder_message=test_message,
            reminder_time=test_time,
            user_name="Test User"
        )
    
    def get_service_status(self) -> dict:
        """Get the status of the email service."""
        return {
            "available": self.is_available(),
            "smtp_configured": self._is_configured(),
            "smtp_server": self.settings.smtp_server,
            "smtp_port": self.settings.smtp_port,
            "email_from": self.settings.email_from,
            "username_configured": self.settings.smtp_username is not None,
            "password_configured": self.settings.smtp_password is not None
        }
    
    def close_connection(self):
        """Close SMTP connection."""
        if self.smtp_server:
            try:
                self.smtp_server.quit()
                print("[EmailService] SMTP connection closed")
            except Exception as e:
                print(f"[EmailService] Error closing SMTP connection: {e}")
            finally:
                self.smtp_server = None


# Global instance
email_service = EmailService()
