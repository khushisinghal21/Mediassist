import os
from dotenv import load_dotenv
from pydantic import BaseModel


load_dotenv()


class Settings(BaseModel):
    gemini_api_key: str | None = os.getenv("GEMINI_API_KEY")
    model_name: str = os.getenv("MODEL_NAME", "gemini-2.0-flash")
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./mediassist.db")
    alert_webhook_url: str | None = os.getenv("ALERT_WEBHOOK_URL")
    
    # Twilio Configuration
    twilio_account_sid: str | None = os.getenv("TWILIO_ACCOUNT_SID")
    twilio_auth_token: str | None = os.getenv("TWILIO_AUTH_TOKEN")
    twilio_phone_number: str | None = os.getenv("TWILIO_PHONE_NUMBER")
    
    # Email Configuration
    smtp_server: str = os.getenv("SMTP_SERVER", "smtp.gmail.com")
    smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
    smtp_username: str | None = os.getenv("SMTP_USERNAME")
    smtp_password: str | None = os.getenv("SMTP_PASSWORD")
    email_from: str | None = os.getenv("EMAIL_FROM")
    
    # MongoDB Configuration
    mongodb_url: str | None = os.getenv("MONGODB_URL")
    mongodb_database: str = os.getenv("MONGODB_DATABASE", "mediassist")

    # allow fields named like model_*
    model_config = {"protected_namespaces": ()}


def get_settings() -> Settings:
    return Settings()


