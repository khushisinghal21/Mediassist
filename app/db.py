import sqlite3
from contextlib import contextmanager
from pathlib import Path

from app.config import get_settings


DB_PATH = Path("mediassist.db")


def init_db() -> None:
    with sqlite3.connect(DB_PATH) as con:
        # Existing reminders table
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                text TEXT NOT NULL,
                time TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        
        # ML Training Data Table
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS distress_training_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                distress_level TEXT NOT NULL,  -- 'Critical', 'High', 'Moderate', 'Low', 'Normal'
                distress_score REAL NOT NULL,  -- 0.0 to 1.0
                features_json TEXT,            -- Extracted features as JSON
                user_id TEXT,                  -- Optional: anonymized user ID
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                source TEXT DEFAULT 'manual'   -- 'manual', 'rule_based', 'ml_prediction'
            )
            """
        )
        
        # Model Artifacts Table
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS ml_models (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                model_name TEXT NOT NULL,
                model_version TEXT NOT NULL,
                model_type TEXT NOT NULL,      -- 'text_classifier', 'ensemble', etc.
                model_path TEXT NOT NULL,      -- Path to serialized model
                training_data_size INTEGER,
                accuracy REAL,
                precision REAL,
                recall REAL,
                f1_score REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_active BOOLEAN DEFAULT FALSE
            )
            """
        )
        
        # Prediction Logs Table
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS distress_predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                text TEXT NOT NULL,
                predicted_level TEXT NOT NULL,
                predicted_score REAL NOT NULL,
                confidence REAL,               -- Model confidence score
                model_version TEXT,
                features_json TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        
        # Feature Engineering Table
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS feature_definitions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                feature_name TEXT NOT NULL UNIQUE,
                feature_type TEXT NOT NULL,    -- 'text', 'numeric', 'categorical'
                extraction_function TEXT,      -- Function name for extraction
                weight REAL DEFAULT 1.0,
                is_active BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        
        # Real-time Interactions Table
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS real_time_interactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                text TEXT NOT NULL,
                distress_score REAL NOT NULL,
                distress_level TEXT NOT NULL,
                confidence REAL NOT NULL,
                agent_used TEXT NOT NULL,
                emotion_label TEXT,
                emotion_score REAL,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                processed BOOLEAN DEFAULT FALSE
            )
            """
        )
        
        # Add emotion columns if they don't exist (for existing databases)
        try:
            con.execute("ALTER TABLE real_time_interactions ADD COLUMN emotion_label TEXT")
        except sqlite3.OperationalError:
            pass  # Column already exists
        
        try:
            con.execute("ALTER TABLE real_time_interactions ADD COLUMN emotion_score REAL")
        except sqlite3.OperationalError:
            pass  # Column already exists
        
        # User Feedback Table
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS user_feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                text TEXT NOT NULL,
                predicted_level TEXT NOT NULL,
                actual_level TEXT NOT NULL,
                feedback_score REAL NOT NULL,  -- 1.0 = correct, 0.0 = incorrect
                comments TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                processed BOOLEAN DEFAULT FALSE
            )
            """
        )
        
        # Model Retrain Log Table
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS model_retrain_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                retrain_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                accuracy REAL,
                training_samples INTEGER,
                trigger_reason TEXT,  -- 'manual', 'continuous_learning', 'scheduled'
                model_version TEXT,
                performance_metrics TEXT  -- JSON string of metrics
            )
            """
        )
        
        # Enhanced Medications Table
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS medications (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                dosage TEXT NOT NULL,
                frequency TEXT NOT NULL,  -- 'daily', 'twice_daily', 'three_times_daily', 'weekly', 'as_needed'
                times TEXT NOT NULL,      -- JSON array of times
                instructions TEXT,
                side_effects TEXT,
                interactions TEXT,
                user_id TEXT NOT NULL,
                is_active BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        
        # Reminder Events Table
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS reminder_events (
                id TEXT PRIMARY KEY,
                medication_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                scheduled_time TIMESTAMP NOT NULL,
                message TEXT NOT NULL,
                status TEXT NOT NULL,     -- 'scheduled', 'delivered', 'missed', 'snoozed'
                reminder_type TEXT NOT NULL,  -- 'medication', 'appointment', 'checkup'
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (medication_id) REFERENCES medications (id)
            )
            """
        )
        
        # Medication Logs Table
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS medication_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                medication_name TEXT NOT NULL,
                taken_time TEXT NOT NULL,  -- 'HH:MM' or 'now'
                logged_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        
        # Prescriptions Table
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS prescriptions (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                image_path TEXT NOT NULL,
                image_filename TEXT NOT NULL,
                extracted_text TEXT,
                medications_json TEXT,  -- JSON array of extracted medications
                doctor_name TEXT,
                pharmacy_info TEXT,
                prescription_date TEXT,
                is_processed BOOLEAN DEFAULT FALSE,
                confidence_score REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )


@contextmanager
def get_conn():
    con = sqlite3.connect(DB_PATH)
    try:
        yield con
    finally:
        con.commit()
        con.close()


# Ensure file exists when app imports
init_db()


