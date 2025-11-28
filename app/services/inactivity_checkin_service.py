"""
Inactivity Check-in Service for MediAssist
Sends check-in messages to users every 3 hours if inactive, and alerts caregivers if no response.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, Optional, List
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.models.user import User
from app.services.companion_agent import CompanionAgent
from app.services.caregiver_alert_service import CaregiverAlertService
from app.services.email_service import EmailService
import os


class InactivityCheckInService:
    """Service for checking in with inactive users and alerting caregivers."""
    
    def __init__(self, scheduler: AsyncIOScheduler):
        self.scheduler = scheduler
        self.companion = CompanionAgent()
        self.caregiver_alert = CaregiverAlertService()
        self.email_service = EmailService()
        self.caregiver_email = os.getenv("CAREGIVER_EMAIL")
        
        # Track pending check-ins: {user_id: check_in_timestamp}
        self.pending_check_ins: Dict[str, datetime] = {}
        
        # Configuration
        self.check_in_interval_hours = 3  # Check every 3 hours
        self.response_timeout_minutes = 60  # Alert caregiver if no response in 60 minutes
        
    def start(self):
        """Start the inactivity check-in scheduler."""
        # Schedule check-in job to run every 3 hours
        self.scheduler.add_job(
            self.check_inactive_users,
            trigger=IntervalTrigger(hours=self.check_in_interval_hours),
            id="inactivity_checkin",
            replace_existing=True,
            max_instances=1
        )
        
        # Schedule pending check-in monitoring (runs every 15 minutes)
        self.scheduler.add_job(
            self.monitor_pending_check_ins,
            trigger=IntervalTrigger(minutes=15),
            id="monitor_pending_checkins",
            replace_existing=True,
            max_instances=1
        )
        
        print(f"[InactivityCheckIn] ✅ Started inactivity check-in service")
        print(f"[InactivityCheckIn] Check-in interval: {self.check_in_interval_hours} hours")
        print(f"[InactivityCheckIn] Response timeout: {self.response_timeout_minutes} minutes")
    
    async def check_inactive_users(self):
        """Check for inactive users and send check-in messages."""
        try:
            print(f"[InactivityCheckIn] 🔍 Checking for inactive users...")
            
            # Get all active users
            users = await User.find_active_users()
            
            if not users:
                print("[InactivityCheckIn] No active users found")
                return
            
            current_time = datetime.utcnow()
            inactive_threshold = current_time - timedelta(hours=self.check_in_interval_hours)
            
            inactive_count = 0
            
            for user in users:
                # Skip if user already has a pending check-in
                if user.pending_check_in:
                    continue
                
                # Check if user is inactive
                last_activity = user.last_activity or user.created_at
                
                if last_activity < inactive_threshold:
                    # User is inactive, send check-in
                    await self.send_check_in(user)
                    inactive_count += 1
            
            if inactive_count > 0:
                print(f"[InactivityCheckIn] ✅ Sent {inactive_count} check-in message(s)")
            else:
                print(f"[InactivityCheckIn] ✅ All users are active")
                
        except Exception as e:
            print(f"[InactivityCheckIn] ❌ Error checking inactive users: {e}")
            import traceback
            traceback.print_exc()
    
    async def send_check_in(self, user: User):
        """Send a check-in message to an inactive user."""
        try:
            check_in_message = (
                "Hi! Just checking in to see how you're doing. "
                "Everything okay? Feel free to reply if you need anything."
            )
            
            # Send check-in through companion agent
            result = await self.companion.chat(
                user_message=check_in_message,
                context=f"User {user.user_id} has been inactive for {self.check_in_interval_hours} hours. This is a friendly check-in message."
            )
            
            # Update user record
            user.last_check_in = datetime.utcnow()
            user.pending_check_in = True
            await user.save()
            
            # Track pending check-in
            self.pending_check_ins[user.user_id] = datetime.utcnow()
            
            # Send check-in via email if user has email configured
            if user.email and self.email_service.is_available():
                try:
                    email_result = self.email_service.send_email(
                        to_email=user.email,
                        subject="💬 MediAssist Check-in",
                        html_content=f"""
                        <!DOCTYPE html>
                        <html>
                        <head>
                            <meta charset="utf-8">
                            <style>
                                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                                .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                                .message-box {{ background-color: #e7f3ff; border-left: 4px solid #2196F3; padding: 20px; border-radius: 5px; }}
                            </style>
                        </head>
                        <body>
                            <div class="container">
                                <h2>Hi! 👋</h2>
                                <div class="message-box">
                                    <p>{check_in_message}</p>
                                </div>
                                <p style="color: #666; font-size: 14px;">Just reply to this email or send a message in the app to let us know you're doing well.</p>
                            </div>
                        </body>
                        </html>
                        """,
                        text_content=f"Hi!\n\n{check_in_message}\n\nJust reply to this email or send a message in the app to let us know you're doing well."
                    )
                    if email_result.get("success"):
                        print(f"[InactivityCheckIn] ✅ Check-in email sent to {user.email}")
                    else:
                        print(f"[InactivityCheckIn] ⚠️ Failed to send check-in email: {email_result.get('error')}")
                except Exception as e:
                    print(f"[InactivityCheckIn] ⚠️ Error sending check-in email: {e}")
            
            print(f"[InactivityCheckIn] 📤 Check-in sent to user {user.user_id}")
            print(f"[InactivityCheckIn] Check-in message: {check_in_message}")
            
        except Exception as e:
            print(f"[InactivityCheckIn] ❌ Error sending check-in to user {user.user_id}: {e}")
    
    async def record_user_activity(self, user_id: str):
        """Record user activity (call this when user sends a message)."""
        try:
            user = await User.find_by_user_id(user_id)
            if user:
                user.last_activity = datetime.utcnow()
                
                # If there was a pending check-in, mark it as responded
                if user.pending_check_in:
                    user.pending_check_in = False
                    if user_id in self.pending_check_ins:
                        del self.pending_check_ins[user_id]
                    print(f"[InactivityCheckIn] ✅ User {user_id} responded to check-in")
                
                await user.save()
        except Exception as e:
            print(f"[InactivityCheckIn] ❌ Error recording activity for user {user_id}: {e}")
    
    async def monitor_pending_check_ins(self):
        """Monitor pending check-ins and alert caregivers if no response."""
        try:
            if not self.pending_check_ins:
                return
            
            current_time = datetime.utcnow()
            timeout_threshold = timedelta(minutes=self.response_timeout_minutes)
            
            users_to_alert = []
            
            for user_id, check_in_time in list(self.pending_check_ins.items()):
                time_since_check_in = current_time - check_in_time
                
                if time_since_check_in >= timeout_threshold:
                    # User hasn't responded, alert caregiver
                    user = await User.find_by_user_id(user_id)
                    if user and user.pending_check_in:
                        users_to_alert.append(user)
            
            # Send alerts for users who haven't responded
            for user in users_to_alert:
                await self.alert_caregiver_no_response(user)
                
        except Exception as e:
            print(f"[InactivityCheckIn] ❌ Error monitoring pending check-ins: {e}")
            import traceback
            traceback.print_exc()
    
    async def alert_caregiver_no_response(self, user: User):
        """Alert caregiver that user hasn't responded to check-in."""
        try:
            if not self.caregiver_email:
                print("[InactivityCheckIn] ⚠️ Caregiver email not configured")
                return
            
            # Calculate time since check-in
            time_since_check_in = datetime.utcnow() - (user.last_check_in or datetime.utcnow())
            hours_inactive = time_since_check_in.total_seconds() / 3600
            
            # Create alert message
            subject = f"⚠️ User Inactivity Alert: {user.user_id}"
            
            html_body = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="utf-8">
                <style>
                    body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                    .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                    .alert-box {{ background-color: #fff3cd; border: 2px solid #ffc107; border-radius: 8px; padding: 20px; margin: 20px 0; }}
                    .info-row {{ margin: 10px 0; padding: 10px; background-color: #f8f9fa; border-radius: 5px; }}
                    .label {{ font-weight: bold; color: #495057; }}
                </style>
            </head>
            <body>
                <div class="container">
                    <div class="alert-box">
                        <h2>⚠️ User Inactivity Alert</h2>
                        <p>The user has not responded to a check-in message.</p>
                    </div>
                    
                    <div class="info-row">
                        <span class="label">User ID:</span> {user.user_id}
                    </div>
                    <div class="info-row">
                        <span class="label">Last Activity:</span> {user.last_activity.strftime('%Y-%m-%d %H:%M:%S') if user.last_activity else 'N/A'}
                    </div>
                    <div class="info-row">
                        <span class="label">Check-in Sent:</span> {user.last_check_in.strftime('%Y-%m-%d %H:%M:%S') if user.last_check_in else 'N/A'}
                    </div>
                    <div class="info-row">
                        <span class="label">Time Since Check-in:</span> {hours_inactive:.1f} hours
                    </div>
                    
                    <div style="background-color: #d1ecf1; padding: 15px; border-radius: 5px; margin: 20px 0;">
                        <strong>Recommended Action:</strong><br>
                        Please check on the user. They have not responded to a check-in message sent {hours_inactive:.1f} hours ago.
                    </div>
                </div>
            </body>
            </html>
            """
            
            text_body = f"""
⚠️ USER INACTIVITY ALERT

User ID: {user.user_id}
Last Activity: {user.last_activity.strftime('%Y-%m-%d %H:%M:%S') if user.last_activity else 'N/A'}
Check-in Sent: {user.last_check_in.strftime('%Y-%m-%d %H:%M:%S') if user.last_check_in else 'N/A'}
Time Since Check-in: {hours_inactive:.1f} hours

Recommended Action:
Please check on the user. They have not responded to a check-in message sent {hours_inactive:.1f} hours ago.

---
This is an automated alert from MediAssist AI Care System
            """
            
            # Send email alert
            result = self.email_service.send_email(
                to_email=self.caregiver_email,
                subject=subject,
                html_content=html_body,
                text_content=text_body
            )
            
            if result.get("success"):
                print(f"[InactivityCheckIn] ✅ Alerted caregiver about user {user.user_id} inactivity")
                # Reset pending check-in to avoid repeated alerts
                user.pending_check_in = False
                await user.save()
                if user.user_id in self.pending_check_ins:
                    del self.pending_check_ins[user.user_id]
            else:
                print(f"[InactivityCheckIn] ❌ Failed to alert caregiver: {result.get('error')}")
                
        except Exception as e:
            print(f"[InactivityCheckIn] ❌ Error alerting caregiver: {e}")
            import traceback
            traceback.print_exc()

