"""
MediAssist Agent - Distress Detection Module (Email Alerts)
-----------------------------------------------------------
Detects distress in user text using Hugging Face model and sends alert email via SMTP.

Logic:
    distress_score = (emotion_score * 0.7) + (keyword_match * 0.3)
    if distress_score > 0.6 → trigger email alert
"""

from transformers import pipeline
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv
import os
import re

# -----------------------------------
# 1. Load Environment Variables (.env)
# -----------------------------------
load_dotenv()

EMAIL_SENDER = os.getenv("EMAIL_SENDER")          # your Gmail address
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD")      # app password / SMTP password
EMAIL_RECEIVER = os.getenv("CAREGIVER_EMAIL")     # caregiver's email
SMTP_SERVER = os.getenv("SMTP_SERVER", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", 587))

# -----------------------------------
# 2. Load Hugging Face Model
# -----------------------------------
print("⏳ Loading emotion detection model...")
emotion_analyzer = pipeline(
    "text-classification",
    model="j-hartmann/emotion-english-distilroberta-base",
    top_k=1
)
print("✅ Model loaded successfully!\n")

# -----------------------------------
# 3. Settings
# -----------------------------------
DISTRESS_EMOTIONS = {"fear", "sadness", "anger", "disgust"}
CONFIDENCE_THRESHOLD = 0.6
DISTRESS_KEYWORDS = {
    "help", "hurt", "pain", "scared", "alone", "emergency",
    "dizzy", "weak", "afraid", "panic", "bleeding", "fall",
    "collapsed", "breathless", "can't breathe", "suffocating"
}

# -----------------------------------
# 4. Helper Functions
# -----------------------------------
def has_distress_keyword(text: str) -> bool:
    """Return True if text contains any distress keyword."""
    text = text.lower()
    for word in DISTRESS_KEYWORDS:
        if re.search(rf"\b{re.escape(word)}\b", text):
            return True
    return False


def analyze_emotion(text: str):
    """Analyze emotion using Hugging Face model."""
    try:
        output = emotion_analyzer(text)
        # Handle both old and new pipeline formats
        if isinstance(output, list) and len(output) > 0:
            if isinstance(output[0], list):  # Newer HF versions (nested)
                result = output[0][0]
            else:  # Older versions (flat list)
                result = output[0]
        else:
            raise ValueError("Empty model output")

        label = result["label"].lower()
        score = float(result["score"])
        return label, score

    except Exception as e:
        print(f"⚠️ Emotion model error: {e}")
        return "unknown", 0.0

def calculate_distress_score(emotion_label, emotion_score, keyword_match):
    """Weighted distress score based on emotion + keyword."""
    emotion_flag = 1 if emotion_label in DISTRESS_EMOTIONS and emotion_score >= CONFIDENCE_THRESHOLD else 0
    keyword_flag = 1 if keyword_match else 0
    if emotion_label in DISTRESS_EMOTIONS:
        distress_score = (emotion_score * 0.7) + (keyword_match * 0.3)
    else:
        distress_score = (keyword_flag * 0.3)  # ignore neutral/happy emotions
    return distress_score


def send_email_alert(user_text, emotion_label, distress_score):
    """Send distress alert email via SMTP."""
    subject = "🚨 MediAssist Alert: Distress Detected"
    body = (
        f"Dear Caregiver,\n\n"
        f"The MediAssist Agent detected signs of emotional distress.\n\n"
        f"Details:\n"
        f"Emotion: {emotion_label}\n"
        f"Distress Score: {distress_score:.2f}\n"
        f"User Message: \"{user_text}\"\n\n"
        f"Please check on the user immediately.\n\n"
        f"- MediAssist AI Agent"
    )

    msg = MIMEMultipart()
    msg["From"] = EMAIL_SENDER
    msg["To"] = EMAIL_RECEIVER
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

    try:
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(EMAIL_SENDER, EMAIL_PASSWORD)
            server.send_message(msg)
        print("📩 Alert email sent successfully!")
    except Exception as e:
        print(f"⚠️ Failed to send email: {e}")


# -----------------------------------
# 5. Core Processing Function
# -----------------------------------
def process_user_message(user_text: str):
    """Detect distress and send email alert if needed."""
    print("\n----------------------------------")
    print(f"🗣️ User Message: {user_text}")

    emotion_label, emotion_score = analyze_emotion(user_text)
    keyword_match = has_distress_keyword(user_text)
    distress_score = calculate_distress_score(emotion_label, emotion_score, keyword_match)

    print(f"🔍 Emotion: {emotion_label} ({emotion_score:.2f})")
    print(f"🔑 Keyword Match: {keyword_match}")
    print(f"📈 Distress Score: {distress_score:.2f}")

    if distress_score > 0.6:
        print("🚨 Distress detected! Sending email alert...")
        send_email_alert(user_text, emotion_label, distress_score)
    else:
        print("✅ No distress detected.")
    print("----------------------------------")


# -----------------------------------
# 6. Demo Run
# -----------------------------------
if __name__ == "__main__":
    test_messages = [
        "I feel so dizzy and scared right now.",
        "Everything is fine, thank you.",
        "I think I fell and hurt my leg badly.",
        "I'm happy today.",
        "I can’t breathe properly, please help me."
    ]

    for msg in test_messages:
        process_user_message(msg)