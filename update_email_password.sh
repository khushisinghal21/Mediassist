#!/bin/bash
# Helper script to update email password in .env file

echo "📧 Email Password Update Helper"
echo "================================"
echo ""

# Check if .env exists
if [ ! -f .env ]; then
    echo "❌ .env file not found!"
    exit 1
fi

echo "Current email configuration:"
grep -E "SMTP_|EMAIL_|CAREGIVER" .env | grep -v "^#" | head -6
echo ""

# Check if password is still a placeholder
if grep -q "SMTP_PASSWORD=APP_PASSWORD_HERE" .env; then
    echo "⚠️  Found placeholder password: APP_PASSWORD_HERE"
    echo ""
    echo "To update your email password:"
    echo "1. Get your Gmail App Password (see instructions below)"
    echo "2. Run this command:"
    echo ""
    echo "   sed -i '' 's/SMTP_PASSWORD=APP_PASSWORD_HERE/SMTP_PASSWORD=YOUR_APP_PASSWORD_HERE/' .env"
    echo ""
    echo "   (Replace YOUR_APP_PASSWORD_HERE with your actual app password)"
    echo ""
    echo "OR manually edit .env and replace:"
    echo "   SMTP_PASSWORD=APP_PASSWORD_HERE"
    echo "with:"
    echo "   SMTP_PASSWORD=your_16_character_app_password"
    echo ""
    echo "📝 Note: Remove spaces from the app password!"
    echo ""
    echo "How to get Gmail App Password:"
    echo "1. Go to: https://myaccount.google.com/security"
    echo "2. Enable 2-Step Verification (if not already enabled)"
    echo "3. Go to: https://myaccount.google.com/apppasswords"
    echo "4. Select 'Mail' and 'Other (Custom name)'"
    echo "5. Enter 'MediAssist' as the name"
    echo "6. Click 'Generate'"
    echo "7. Copy the 16-character password (remove spaces)"
    echo ""
else
    echo "✅ Email password appears to be set (not a placeholder)"
    echo ""
    echo "To verify your email setup, run:"
    echo "   python3 test_email_setup.py"
    echo ""
fi

