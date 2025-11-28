#!/usr/bin/env python3
"""
Test script to verify email configuration for caregiver alerts.
Run this script to test if email notifications are properly configured.
"""

import os
import sys
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def test_email_config():
    """Test email configuration."""
    print("=" * 60)
    print("📧 Testing Email Configuration for Caregiver Alerts")
    print("=" * 60)
    print()
    
    # Check required environment variables
    required_vars = {
        "SMTP_SERVER": os.getenv("SMTP_SERVER"),
        "SMTP_PORT": os.getenv("SMTP_PORT"),
        "SMTP_USERNAME": os.getenv("SMTP_USERNAME"),
        "SMTP_PASSWORD": os.getenv("SMTP_PASSWORD"),
        "EMAIL_FROM": os.getenv("EMAIL_FROM"),
        "CAREGIVER_EMAIL": os.getenv("CAREGIVER_EMAIL"),
    }
    
    print("1. Checking Environment Variables:")
    print("-" * 60)
    all_set = True
    for var_name, var_value in required_vars.items():
        if var_value:
            # Mask password for security
            display_value = var_value if var_name != "SMTP_PASSWORD" else ("*" * len(var_value) if var_value != "APP_PASSWORD_HERE" else "❌ NOT SET (placeholder)")
            status = "✅" if var_value != "APP_PASSWORD_HERE" else "❌"
            print(f"   {status} {var_name}: {display_value}")
            if var_value == "APP_PASSWORD_HERE":
                all_set = False
        else:
            print(f"   ❌ {var_name}: NOT SET")
            all_set = False
    print()
    
    if not all_set:
        print("⚠️  WARNING: Some required variables are not set!")
        print()
        print("To fix this:")
        print("1. Open your .env file")
        print("2. Replace 'APP_PASSWORD_HERE' with your actual Gmail App Password")
        print("3. Make sure to remove spaces from the app password")
        print("4. See EMAIL_SETUP.md for detailed instructions")
        print()
        return False
    
    # Test email service
    print("2. Testing Email Service:")
    print("-" * 60)
    try:
        from app.services.email_service import EmailService
        
        email_service = EmailService()
        
        if email_service.is_available():
            print("   ✅ Email service is available and configured")
            print()
            
            # Test sending email
            print("3. Testing Email Sending:")
            print("-" * 60)
            caregiver_email = os.getenv("CAREGIVER_EMAIL")
            
            if caregiver_email:
                print(f"   📤 Sending test email to: {caregiver_email}")
                result = email_service.send_test_email(caregiver_email)
                
                if result.get("success"):
                    print("   ✅ Test email sent successfully!")
                    print(f"   📬 Check inbox: {caregiver_email}")
                    print()
                    return True
                else:
                    print(f"   ❌ Failed to send test email: {result.get('error')}")
                    print()
                    return False
            else:
                print("   ❌ CAREGIVER_EMAIL not set")
                return False
        else:
            print("   ❌ Email service is not available")
            print("   Check your SMTP configuration in .env file")
            print()
            return False
            
    except Exception as e:
        print(f"   ❌ Error testing email service: {e}")
        print()
        return False

def test_caregiver_alert_service():
    """Test caregiver alert service."""
    print("4. Testing Caregiver Alert Service:")
    print("-" * 60)
    try:
        from app.services.caregiver_alert_service import CaregiverAlertService
        import asyncio
        
        alert_service = CaregiverAlertService()
        
        if alert_service.is_configured():
            print("   ✅ Caregiver alert service is configured")
            print()
            
            # Test sending a distress alert
            print("5. Testing Distress Alert Email:")
            print("-" * 60)
            print("   📤 Sending test distress alert...")
            
            async def send_test_alert():
                result = await alert_service.send_distress_alert(
                    user_id="test_user",
                    text="This is a test distress message to verify email alerts are working.",
                    sentiment_label="sadness",
                    sentiment_confidence=0.85,
                    distress_score=0.75,
                    distress_level="High"
                )
                return result
            
            result = asyncio.run(send_test_alert())
            
            if result.get("success"):
                print("   ✅ Distress alert email sent successfully!")
                print(f"   📬 Check caregiver inbox: {os.getenv('CAREGIVER_EMAIL')}")
                print(f"   📅 Sent at: {result.get('sent_at', 'N/A')}")
                print(f"   🚨 Distress level: {result.get('distress_level', 'N/A')}")
                print()
                return True
            else:
                print(f"   ❌ Failed to send distress alert: {result.get('error')}")
                print()
                return False
        else:
            print("   ❌ Caregiver alert service is not configured")
            print("   Make sure CAREGIVER_EMAIL is set in .env file")
            print()
            return False
            
    except Exception as e:
        print(f"   ❌ Error testing caregiver alert service: {e}")
        import traceback
        traceback.print_exc()
        print()
        return False

if __name__ == "__main__":
    print()
    
    # Test email config
    email_ok = test_email_config()
    
    if email_ok:
        # Test caregiver alert service
        alert_ok = test_caregiver_alert_service()
        
        print("=" * 60)
        if alert_ok:
            print("✅ ALL TESTS PASSED!")
            print("   Email notifications for caregiver alerts are working correctly.")
        else:
            print("⚠️  Email service works, but caregiver alert test failed.")
        print("=" * 60)
    else:
        print("=" * 60)
        print("❌ SETUP INCOMPLETE")
        print("   Please configure your email settings in .env file")
        print("   See EMAIL_SETUP.md for detailed instructions")
        print("=" * 60)
        sys.exit(1)
    
    print()

