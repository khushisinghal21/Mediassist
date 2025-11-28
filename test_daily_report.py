#!/usr/bin/env python3
"""
Test script to verify daily emotion report generation.
"""

import asyncio
from datetime import datetime, timedelta
from app.services.daily_report_service import DailyReportService
from apscheduler.schedulers.asyncio import AsyncIOScheduler


async def test_daily_report():
    """Test daily report generation."""
    print("=" * 60)
    print("📊 Testing Daily Emotion Report Generation")
    print("=" * 60)
    print()
    
    try:
        # Create a test scheduler
        scheduler = AsyncIOScheduler()
        scheduler.start()
        
        # Create report service
        report_service = DailyReportService(scheduler)
        
        # Test report generation for a user
        print("📤 Generating test report...")
        print("-" * 60)
        
        # You can test with a specific user_id
        user_id = "test_user"  # Change to actual user_id for testing
        
        report = await report_service.generate_user_report(user_id)
        
        if report:
            print("✅ Report generated successfully!")
            print()
            print("Report Summary:")
            print(f"  User: {report.get('user_name', report['user_id'])}")
            print(f"  Date: {report['date']}")
            print(f"  Total Interactions: {report['total_interactions']}")
            print(f"  Average Distress Score: {report['avg_distress_score']:.2f}")
            print(f"  Max Distress Score: {report['max_distress_score']:.2f}")
            print()
            
            if report['emotions']:
                print("Emotions:")
                for emotion, count in sorted(report['emotions'].items(), key=lambda x: x[1], reverse=True):
                    print(f"  {emotion}: {count}")
            else:
                print("  No emotion data available")
            
            print()
            if report['distress_levels']:
                print("Distress Levels:")
                for level, count in sorted(report['distress_levels'].items(), key=lambda x: x[1], reverse=True):
                    print(f"  {level}: {count}")
            else:
                print("  No distress data available")
            
            print()
            print("📧 Testing email sending...")
            await report_service.send_report_to_caregiver(user_id, report)
            print()
            print("✅ Test complete! Check caregiver email for the report.")
        else:
            print("⚠️ No report generated (user may not have interactions today)")
        
        scheduler.shutdown()
        
    except Exception as e:
        print(f"❌ Error testing daily report: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(test_daily_report())

