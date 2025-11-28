#!/usr/bin/env python3
"""
Test script to verify voice note generation and email attachment for caregiver alerts.
"""

import asyncio
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

async def test_voice_note_alert():
    """Test caregiver alert with voice note."""
    print("=" * 60)
    print("📧 Testing Caregiver Alert with Voice Note")
    print("=" * 60)
    print()
    
    try:
        from app.services.caregiver_alert_service import CaregiverAlertService
        
        alert_service = CaregiverAlertService()
        
        if not alert_service.is_configured():
            print("❌ Caregiver alert service is not configured")
            print("   Make sure CAREGIVER_EMAIL is set in .env file")
            return False
        
        print("✅ Caregiver alert service is configured")
        print()
        
        # Test sending a distress alert with voice note
        print("📤 Sending test distress alert with voice note...")
        print("-" * 60)
        
        result = await alert_service.send_distress_alert(
            user_id="test_user",
            text="This is a test distress message. I'm feeling very sad and need help immediately.",
            sentiment_label="sadness",
            sentiment_confidence=0.85,
            distress_score=0.75,
            distress_level="High"
        )
        
        if result.get("success"):
            print("✅ Distress alert with voice note sent successfully!")
            print(f"   📬 Check caregiver inbox: {os.getenv('CAREGIVER_EMAIL')}")
            print(f"   📅 Sent at: {result.get('sent_at', 'N/A')}")
            print(f"   🚨 Distress level: {result.get('distress_level', 'N/A')}")
            print()
            print("📎 The email should contain:")
            print("   - Text message with alert details")
            print("   - Voice note attachment (MP3 file)")
            print()
            return True
        else:
            print(f"❌ Failed to send distress alert: {result.get('error')}")
            print()
            return False
            
    except Exception as e:
        print(f"❌ Error testing voice note alert: {e}")
        import traceback
        traceback.print_exc()
        print()
        return False

async def test_critical_alert():
    """Test critical emergency alert with voice note."""
    print("=" * 60)
    print("🚨 Testing Critical Emergency Alert with Voice Note")
    print("=" * 60)
    print()
    
    try:
        from app.services.caregiver_alert_service import CaregiverAlertService
        
        alert_service = CaregiverAlertService()
        
        print("📤 Sending CRITICAL emergency alert with voice note...")
        print("-" * 60)
        
        result = await alert_service.send_distress_alert(
            user_id="test_user",
            text="EMERGENCY! I need immediate help! I can't breathe and I'm in severe pain!",
            sentiment_label="fear",
            sentiment_confidence=0.95,
            distress_score=0.90,
            distress_level="Critical"
        )
        
        if result.get("success"):
            print("✅ Critical emergency alert with voice note sent successfully!")
            print(f"   📬 Check caregiver inbox: {os.getenv('CAREGIVER_EMAIL')}")
            print()
            return True
        else:
            print(f"❌ Failed to send critical alert: {result.get('error')}")
            return False
            
    except Exception as e:
        print(f"❌ Error testing critical alert: {e}")
        return False

if __name__ == "__main__":
    print()
    
    # Test regular alert with voice note
    success1 = asyncio.run(test_voice_note_alert())
    
    print()
    input("Press Enter to test critical emergency alert...")
    print()
    
    # Test critical alert with voice note
    success2 = asyncio.run(test_critical_alert())
    
    print()
    print("=" * 60)
    if success1 and success2:
        print("✅ ALL TESTS PASSED!")
        print("   Voice note alerts are working correctly.")
        print("   Check the caregiver email inbox for:")
        print("   - Text message in email body")
        print("   - Voice note MP3 file attachment")
    else:
        print("⚠️  Some tests failed. Check the errors above.")
    print("=" * 60)
    print()

