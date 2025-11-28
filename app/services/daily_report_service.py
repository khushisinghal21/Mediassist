"""
Daily Emotion Report Service for MediAssist
Generates and emails daily reports about user emotion levels to caregivers.
"""

import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from collections import Counter, defaultdict
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.db import get_conn
from app.services.email_service import EmailService
from app.models.user import User


class DailyReportService:
    """Service for generating and sending daily emotion reports to caregivers."""
    
    def __init__(self, scheduler: AsyncIOScheduler):
        self.scheduler = scheduler
        self.email_service = EmailService()
        self.caregiver_email = os.getenv("CAREGIVER_EMAIL")
        
    def start(self):
        """Start the daily report scheduler."""
        # Schedule report to run daily at 11:00 PM
        self.scheduler.add_job(
            self.generate_and_send_daily_reports,
            trigger=CronTrigger(hour=23, minute=0),  # 11:00 PM daily
            id="daily_emotion_report",
            replace_existing=True,
            max_instances=1
        )
        
        print(f"[DailyReport] ✅ Started daily emotion report service")
        print(f"[DailyReport] Report schedule: Daily at 11:00 PM")
    
    async def generate_and_send_daily_reports(self):
        """Generate and send daily reports for all active users."""
        try:
            print(f"[DailyReport] 📊 Generating daily emotion reports...")
            
            # Get all active users
            users = await User.find_active_users()
            
            if not users:
                print("[DailyReport] No active users found")
                return
            
            # Generate report for each user
            for user in users:
                try:
                    report = await self.generate_user_report(user.user_id)
                    if report:
                        await self.send_report_to_caregiver(user.user_id, report)
                except Exception as e:
                    print(f"[DailyReport] ❌ Error generating report for user {user.user_id}: {e}")
            
            print(f"[DailyReport] ✅ Daily reports generated and sent")
            
        except Exception as e:
            print(f"[DailyReport] ❌ Error generating daily reports: {e}")
            import traceback
            traceback.print_exc()
    
    async def generate_user_report(self, user_id: str) -> Optional[Dict]:
        """Generate daily emotion report for a specific user."""
        try:
            # Get today's date range
            today = datetime.now().date()
            start_of_day = datetime.combine(today, datetime.min.time())
            end_of_day = datetime.combine(today, datetime.max.time())
            
            # Query interactions from today
            with get_conn() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT 
                        text,
                        distress_score,
                        distress_level,
                        timestamp,
                        confidence,
                        emotion_label,
                        emotion_score
                    FROM real_time_interactions
                    WHERE user_id = ? 
                    AND timestamp >= ? 
                    AND timestamp <= ?
                    ORDER BY timestamp
                """, (user_id, start_of_day, end_of_day))
                
                interactions = cursor.fetchall()
            
            if not interactions:
                # No interactions today
                return {
                    'user_id': user_id,
                    'date': today.strftime('%Y-%m-%d'),
                    'total_interactions': 0,
                    'emotions': {},
                    'distress_levels': {},
                    'avg_distress_score': 0.0,
                    'peak_distress': None,
                    'interactions': []
                }
            
            # Process interactions
            emotions = Counter()
            distress_levels = Counter()
            distress_scores = []
            peak_distress = None
            max_distress_score = 0.0
            
            interactions_data = []
            
            for interaction in interactions:
                # Handle both old format (5 fields) and new format (7 fields with emotion)
                if len(interaction) >= 7:
                    text, distress_score, distress_level, timestamp, confidence, emotion_label, emotion_score = interaction
                    # Use stored emotion if available, otherwise infer
                    emotion = emotion_label if emotion_label else self._infer_emotion_from_distress(distress_level, distress_score)
                else:
                    text, distress_score, distress_level, timestamp, confidence = interaction[:5]
                    emotion = self._infer_emotion_from_distress(distress_level, distress_score)
                
                emotions[emotion] += 1
                distress_levels[distress_level] += 1
                distress_scores.append(distress_score)
                
                # Track peak distress
                if distress_score > max_distress_score:
                    max_distress_score = distress_score
                    peak_distress = {
                        'time': timestamp,
                        'score': distress_score,
                        'level': distress_level,
                        'text': text[:100] + '...' if len(text) > 100 else text
                    }
                
                interactions_data.append({
                    'time': timestamp,
                    'text': text[:50] + '...' if len(text) > 50 else text,
                    'distress_score': round(distress_score, 2),
                    'distress_level': distress_level,
                    'emotion': emotion
                })
            
            # Calculate averages
            avg_distress_score = sum(distress_scores) / len(distress_scores) if distress_scores else 0.0
            
            # Get user info
            try:
                user = await User.find_by_user_id(user_id)
                user_name = user.profile.first_name if user and user.profile.first_name else user_id
            except Exception:
                # If user not found or error, just use user_id
                user_name = user_id
            
            return {
                'user_id': user_id,
                'user_name': user_name,
                'date': today.strftime('%Y-%m-%d'),
                'total_interactions': len(interactions),
                'emotions': dict(emotions),
                'distress_levels': dict(distress_levels),
                'avg_distress_score': round(avg_distress_score, 2),
                'max_distress_score': round(max_distress_score, 2),
                'peak_distress': peak_distress,
                'interactions': interactions_data[-10:]  # Last 10 interactions
            }
            
        except Exception as e:
            print(f"[DailyReport] ❌ Error generating report for user {user_id}: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def _infer_emotion_from_distress(self, distress_level: str, distress_score: float) -> str:
        """Infer emotion from distress level and score."""
        if distress_level in ['Critical', 'High']:
            if distress_score >= 0.8:
                return 'Fear/Anxiety'
            elif distress_score >= 0.6:
                return 'Sadness/Worry'
            else:
                return 'Concern'
        elif distress_level == 'Moderate':
            return 'Mild Concern'
        elif distress_level == 'Low':
            return 'Slight Discomfort'
        else:
            return 'Neutral/Positive'
    
    async def send_report_to_caregiver(self, user_id: str, report: Dict):
        """Send daily report email to caregiver."""
        try:
            if not self.caregiver_email:
                print("[DailyReport] ⚠️ Caregiver email not configured")
                return
            
            if not self.email_service.is_available():
                print("[DailyReport] ⚠️ Email service not available")
                return
            
            # Generate HTML report
            html_body = self._create_report_html(report)
            text_body = self._create_report_text(report)
            
            # Email subject
            subject = f"📊 Daily Emotion Report - {report.get('user_name', user_id)} - {report['date']}"
            
            # Send email
            result = self.email_service.send_email(
                to_email=self.caregiver_email,
                subject=subject,
                html_content=html_body,
                text_content=text_body
            )
            
            if result.get("success"):
                print(f"[DailyReport] ✅ Daily report sent to caregiver for user {user_id}")
            else:
                print(f"[DailyReport] ❌ Failed to send report: {result.get('error')}")
                
        except Exception as e:
            print(f"[DailyReport] ❌ Error sending report: {e}")
            import traceback
            traceback.print_exc()
    
    def _create_report_html(self, report: Dict) -> str:
        """Create HTML email body for daily report."""
        user_name = report.get('user_name', report['user_id'])
        date = report['date']
        total = report['total_interactions']
        
        # Emotion distribution
        emotions_html = ""
        if report['emotions']:
            for emotion, count in sorted(report['emotions'].items(), key=lambda x: x[1], reverse=True):
                percentage = (count / total * 100) if total > 0 else 0
                emotions_html += f"""
                <div style="margin: 8px 0; padding: 10px; background-color: #f8f9fa; border-radius: 5px;">
                    <strong>{emotion}:</strong> {count} interactions ({percentage:.1f}%)
                </div>
                """
        else:
            emotions_html = "<p style='color: #666;'>No emotion data available</p>"
        
        # Distress levels
        distress_html = ""
        if report['distress_levels']:
            for level, count in sorted(report['distress_levels'].items(), key=lambda x: x[1], reverse=True):
                percentage = (count / total * 100) if total > 0 else 0
                color = self._get_distress_color(level)
                distress_html += f"""
                <div style="margin: 8px 0; padding: 10px; background-color: {color}; border-radius: 5px; border-left: 4px solid {self._get_distress_border_color(level)};">
                    <strong>{level}:</strong> {count} interactions ({percentage:.1f}%)
                </div>
                """
        else:
            distress_html = "<p style='color: #666;'>No distress data available</p>"
        
        # Peak distress
        peak_html = ""
        if report.get('peak_distress'):
            peak = report['peak_distress']
            peak_time = peak['time'].strftime('%I:%M %p') if isinstance(peak['time'], datetime) else str(peak['time'])
            peak_text_escaped = peak['text'].replace('"', '&quot;').replace("'", "&#39;")
            peak_html = f"""
            <div style="background-color: #fff3cd; border: 2px solid #ffc107; border-radius: 8px; padding: 15px; margin: 15px 0;">
                <strong>Peak Distress Event:</strong><br>
                <strong>Time:</strong> {peak_time}<br>
                <strong>Level:</strong> {peak['level']} (Score: {peak['score']:.2f})<br>
                <strong>Message:</strong> &quot;{peak_text_escaped}&quot;
            </div>
            """
        else:
            peak_html = "<p style='color: #666;'>No significant distress events today</p>"
        
        # Recent interactions
        interactions_html = ""
        if report.get('interactions'):
            interactions_html = "<h3 style='color: #495057; margin-top: 20px;'>Recent Interactions:</h3>"
            for interaction in report['interactions'][-5:]:  # Last 5
                time_str = interaction['time'].strftime('%I:%M %p') if isinstance(interaction['time'], datetime) else str(interaction['time'])
                interaction_text = interaction['text'].replace('"', '&quot;').replace("'", "&#39;")
                time_str_escaped = time_str.replace("'", "&#39;")
                emotion_escaped = interaction['emotion'].replace("'", "&#39;")
                level_escaped = interaction['distress_level'].replace("'", "&#39;")
                interactions_html += f"""
                <div style="margin: 8px 0; padding: 10px; background-color: #f8f9fa; border-radius: 5px; border-left: 3px solid #007bff;">
                    <strong>{time_str_escaped}</strong> - {emotion_escaped} ({level_escaped})<br>
                    <em>&quot;{interaction_text}&quot;</em>
                </div>
                """
        
        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Daily Emotion Report</title>
            <style>
                body {{
                    font-family: Arial, sans-serif;
                    line-height: 1.6;
                    color: #333;
                    max-width: 800px;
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
                    background-color: #2c5aa0;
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
                .summary-box {{
                    background-color: #e7f3ff;
                    border-left: 4px solid #2196F3;
                    padding: 20px;
                    border-radius: 5px;
                    margin: 20px 0;
                }}
                .metric {{
                    display: inline-block;
                    margin: 10px 20px 10px 0;
                    padding: 10px 15px;
                    background-color: white;
                    border-radius: 5px;
                    box-shadow: 0 2px 4px rgba(0,0,0,0.1);
                }}
                .metric-value {{
                    font-size: 28px;
                    font-weight: bold;
                    color: #2c5aa0;
                }}
                .metric-label {{
                    font-size: 12px;
                    color: #666;
                    text-transform: uppercase;
                }}
                .section {{
                    margin: 25px 0;
                }}
                .section h2 {{
                    color: #2c5aa0;
                    border-bottom: 2px solid #2c5aa0;
                    padding-bottom: 10px;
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
                    <h1>📊 Daily Emotion Report</h1>
                    <p style="margin: 5px 0 0 0;">{user_name} - {date}</p>
                </div>
                
                <div class="summary-box">
                    <div class="metric">
                        <div class="metric-value">{total}</div>
                        <div class="metric-label">Total Interactions</div>
                    </div>
                    <div class="metric">
                        <div class="metric-value">{report['avg_distress_score']:.2f}</div>
                        <div class="metric-label">Avg Distress Score</div>
                    </div>
                    <div class="metric">
                        <div class="metric-value">{report['max_distress_score']:.2f}</div>
                        <div class="metric-label">Max Distress Score</div>
                    </div>
                </div>
                
                <div class="section">
                    <h2>Emotion Distribution</h2>
                    {emotions_html}
                </div>
                
                <div class="section">
                    <h2>Distress Levels</h2>
                    {distress_html}
                </div>
                
                <div class="section">
                    <h2>Peak Distress Event</h2>
                    {peak_html}
                </div>
                
                {interactions_html}
                
                <div class="footer">
                    <p>This is an automated daily report from MediAssist AI Care System</p>
                    <p>Generated at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                </div>
            </div>
        </body>
        </html>
        """
        return html
    
    def _create_report_text(self, report: Dict) -> str:
        """Create plain text email body for daily report."""
        user_name = report.get('user_name', report['user_id'])
        date = report['date']
        
        text = f"""
📊 DAILY EMOTION REPORT
======================

User: {user_name}
Date: {date}

SUMMARY
-------
Total Interactions: {report['total_interactions']}
Average Distress Score: {report['avg_distress_score']:.2f}
Maximum Distress Score: {report['max_distress_score']:.2f}

EMOTION DISTRIBUTION
--------------------
"""
        if report['emotions']:
            for emotion, count in sorted(report['emotions'].items(), key=lambda x: x[1], reverse=True):
                percentage = (count / report['total_interactions'] * 100) if report['total_interactions'] > 0 else 0
                text += f"{emotion}: {count} interactions ({percentage:.1f}%)\n"
        else:
            text += "No emotion data available\n"
        
        text += "\nDISTRESS LEVELS\n---------------\n"
        if report['distress_levels']:
            for level, count in sorted(report['distress_levels'].items(), key=lambda x: x[1], reverse=True):
                percentage = (count / report['total_interactions'] * 100) if report['total_interactions'] > 0 else 0
                text += f"{level}: {count} interactions ({percentage:.1f}%)\n"
        else:
            text += "No distress data available\n"
        
        if report.get('peak_distress'):
            peak = report['peak_distress']
            peak_time = peak['time'].strftime('%I:%M %p') if isinstance(peak['time'], datetime) else str(peak['time'])
            text += f"""
PEAK DISTRESS EVENT
-------------------
Time: {peak_time}
Level: {peak['level']} (Score: {peak['score']:.2f})
Message: "{peak['text']}"
"""
        
        text += f"""
---
This is an automated daily report from MediAssist AI Care System
Generated at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
"""
        return text.strip()
    
    def _get_distress_color(self, level: str) -> str:
        """Get background color for distress level."""
        colors = {
            'Critical': '#f8d7da',
            'High': '#fff3cd',
            'Moderate': '#d1ecf1',
            'Low': '#d4edda',
            'Mild': '#e2e3e5',
            'Normal': '#f8f9fa'
        }
        return colors.get(level, '#f8f9fa')
    
    def _get_distress_border_color(self, level: str) -> str:
        """Get border color for distress level."""
        colors = {
            'Critical': '#dc3545',
            'High': '#ffc107',
            'Moderate': '#17a2b8',
            'Low': '#28a745',
            'Mild': '#6c757d',
            'Normal': '#6c757d'
        }
        return colors.get(level, '#6c757d')

