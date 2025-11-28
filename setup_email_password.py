#!/usr/bin/env python3
"""
Interactive script to help set up email password for caregiver alerts.
"""

import os
import re
from pathlib import Path

def update_env_password():
    """Update SMTP_PASSWORD in .env file."""
    env_path = Path(".env")
    
    if not env_path.exists():
        print("❌ .env file not found!")
        return False
    
    # Read current .env
    with open(env_path, 'r') as f:
        content = f.read()
    
    # Check current password
    current_match = re.search(r'SMTP_PASSWORD=(.+)', content)
    if current_match:
        current_password = current_match.group(1).strip()
        if current_password != "APP_PASSWORD_HERE":
            print(f"✅ Password is already set (length: {len(current_password)} characters)")
            response = input("Do you want to update it? (y/n): ").strip().lower()
            if response != 'y':
                return True
        else:
            print("⚠️  Current password is a placeholder: APP_PASSWORD_HERE")
    
    # Check for commented password
    commented_match = re.search(r'#\s*SMTP_PASSWORD=(.+)', content)
    if commented_match:
        commented_password = commented_match.group(1).strip()
        print(f"\n📝 Found a commented password in your .env file")
        print(f"   Commented password: {commented_password}")
        response = input("Do you want to use this password? (y/n): ").strip().lower()
        if response == 'y':
            # Remove spaces from password
            clean_password = commented_password.replace(' ', '')
            # Update .env
            new_content = re.sub(
                r'SMTP_PASSWORD=APP_PASSWORD_HERE',
                f'SMTP_PASSWORD={clean_password}',
                content
            )
            with open(env_path, 'w') as f:
                f.write(new_content)
            print(f"✅ Updated .env with password (length: {len(clean_password)} characters)")
            return True
    
    # Ask for new password
    print("\n📧 Enter your Gmail App Password:")
    print("   (Get it from: https://myaccount.google.com/apppasswords)")
    print("   (Remove spaces if present)")
    print()
    new_password = input("App Password: ").strip()
    
    if not new_password:
        print("❌ Password cannot be empty!")
        return False
    
    # Remove spaces
    clean_password = new_password.replace(' ', '')
    
    # Update .env
    new_content = re.sub(
        r'SMTP_PASSWORD=.+',
        f'SMTP_PASSWORD={clean_password}',
        content
    )
    
    with open(env_path, 'w') as f:
        f.write(new_content)
    
    print(f"✅ Updated .env with password (length: {len(clean_password)} characters)")
    return True

def main():
    print("=" * 60)
    print("📧 Email Password Setup for Caregiver Alerts")
    print("=" * 60)
    print()
    
    if update_env_password():
        print()
        print("✅ Password updated successfully!")
        print()
        print("Next steps:")
        print("1. Test the email configuration:")
        print("   python3 test_email_setup.py")
        print()
        print("2. Start your server:")
        print("   uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload")
        print()
    else:
        print()
        print("❌ Failed to update password")
        print("   Please manually edit .env file and set SMTP_PASSWORD")
        print()

if __name__ == "__main__":
    main()

