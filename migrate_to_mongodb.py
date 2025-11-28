#!/usr/bin/env python3
"""
Migration script from SQLite to MongoDB for MediAssist
This script helps migrate existing data from SQLite to MongoDB.
"""

import asyncio
import sqlite3
import os
from datetime import datetime
from typing import Dict, List, Any
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import MongoDB models and repositories
from app.mongodb import mongodb
from app.models.user import User, UserProfile, NotificationPreferences
from app.models.prescription import Prescription, ExtractedMedication, PrescriptionMetadata
from app.models.medication import Medication, MedicationDosage, MedicationSchedule, MedicationFrequency
from app.models.reminder import Reminder, ReminderFrequency
from app.repositories.user_repository import user_repository
from app.repositories.prescription_repository import prescription_repository


class SQLiteToMongoMigrator:
    """Migrates data from SQLite to MongoDB."""
    
    def __init__(self, sqlite_db_path: str = "mediassist.db"):
        self.sqlite_db_path = sqlite_db_path
        self.migrated_users = set()
        self.migrated_prescriptions = set()
        self.migrated_reminders = set()
        
    async def initialize_mongodb(self) -> bool:
        """Initialize MongoDB connection."""
        print("🔗 Connecting to MongoDB...")
        success = await mongodb.connect_to_mongo()
        if success:
            print("✅ MongoDB connection established")
        else:
            print("❌ Failed to connect to MongoDB")
        return success
    
    def get_sqlite_connection(self) -> sqlite3.Connection:
        """Get SQLite database connection."""
        if not os.path.exists(self.sqlite_db_path):
            raise FileNotFoundError(f"SQLite database not found: {self.sqlite_db_path}")
        
        return sqlite3.connect(self.sqlite_db_path)
    
    async def migrate_users(self) -> int:
        """Migrate users from SQLite to MongoDB."""
        print("\n👥 Migrating users...")
        
        conn = self.get_sqlite_connection()
        cursor = conn.cursor()
        
        # Get all unique user_ids from various tables
        user_ids = set()
        
        # From reminders table
        cursor.execute("SELECT DISTINCT user_id FROM reminders")
        user_ids.update(row[0] for row in cursor.fetchall())
        
        # From prescriptions table (if it exists)
        try:
            cursor.execute("SELECT DISTINCT user_id FROM prescriptions")
            user_ids.update(row[0] for row in cursor.fetchall())
        except sqlite3.OperationalError:
            print("   ℹ️  No prescriptions table found in SQLite")
        
        # From other tables that might have user_id
        tables_to_check = [
            "distress_training_data",
            "distress_predictions", 
            "real_time_interactions",
            "user_feedback",
            "medications",
            "reminder_events",
            "medication_logs"
        ]
        
        for table in tables_to_check:
            try:
                cursor.execute(f"SELECT DISTINCT user_id FROM {table}")
                user_ids.update(row[0] for row in cursor.fetchall())
            except sqlite3.OperationalError:
                continue
        
        conn.close()
        
        migrated_count = 0
        for user_id in user_ids:
            try:
                # Check if user already exists in MongoDB
                existing_user = await user_repository.find_by_user_id(user_id)
                if existing_user:
                    print(f"   ⏭️  User {user_id} already exists in MongoDB")
                    self.migrated_users.add(user_id)
                    continue
                
                # Create user in MongoDB
                user = await user_repository.create_user(
                    user_id=user_id,
                    username=user_id,  # Use user_id as username
                    profile=UserProfile()
                )
                
                print(f"   ✅ Migrated user: {user_id}")
                self.migrated_users.add(user_id)
                migrated_count += 1
                
            except Exception as e:
                print(f"   ❌ Failed to migrate user {user_id}: {e}")
        
        print(f"✅ Migrated {migrated_count} users")
        return migrated_count
    
    async def migrate_prescriptions(self) -> int:
        """Migrate prescriptions from SQLite to MongoDB."""
        print("\n📄 Migrating prescriptions...")
        
        conn = self.get_sqlite_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                SELECT id, user_id, image_path, image_filename, extracted_text,
                       medications_json, doctor_name, prescription_date,
                       confidence_score, created_at
                FROM prescriptions
            """)
            prescriptions = cursor.fetchall()
            
            migrated_count = 0
            for prescription_data in prescriptions:
                try:
                    prescription_id, user_id, image_path, image_filename, extracted_text, \
                    medications_json, doctor_name, prescription_date, confidence_score, created_at = prescription_data
                    
                    # Check if user exists
                    if user_id not in self.migrated_users:
                        print(f"   ⚠️  Skipping prescription {prescription_id}: user {user_id} not migrated")
                        continue
                    
                    # Parse medications JSON
                    medications = []
                    if medications_json:
                        import json
                        try:
                            med_data = json.loads(medications_json)
                            for med in med_data:
                                medication = ExtractedMedication(
                                    name=med.get("name", ""),
                                    dosage=med.get("dosage"),
                                    frequency=med.get("frequency"),
                                    instructions=med.get("instructions"),
                                    confidence=med.get("confidence", 0.0)
                                )
                                medications.append(medication)
                        except json.JSONDecodeError:
                            pass
                    
                    # Create prescription in MongoDB
                    prescription = await prescription_repository.create_prescription(
                        user_id=user_id,
                        image_path=image_path,
                        image_filename=image_filename,
                        extracted_text=extracted_text,
                        medications=medications,
                        doctor_name=doctor_name,
                        pharmacy_info=None,  # Not in SQLite schema
                        prescription_date=prescription_date,
                        confidence_score=confidence_score or 0.0
                    )
                    
                    # Update created_at timestamp
                    if created_at:
                        prescription.created_at = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
                        await prescription.save()
                    
                    print(f"   ✅ Migrated prescription: {prescription_id}")
                    self.migrated_prescriptions.add(str(prescription.id))
                    migrated_count += 1
                    
                except Exception as e:
                    print(f"   ❌ Failed to migrate prescription {prescription_id}: {e}")
            
            conn.close()
            print(f"✅ Migrated {migrated_count} prescriptions")
            return migrated_count
            
        except sqlite3.OperationalError:
            print("   ℹ️  No prescriptions table found in SQLite")
            conn.close()
            return 0
    
    async def migrate_reminders(self) -> int:
        """Migrate reminders from SQLite to MongoDB."""
        print("\n⏰ Migrating reminders...")
        
        conn = self.get_sqlite_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                SELECT id, user_id, text, time, created_at
                FROM reminders
            """)
            reminders = cursor.fetchall()
            
            migrated_count = 0
            for reminder_data in reminders:
                try:
                    reminder_id, user_id, text, time, created_at = reminder_data
                    
                    # Check if user exists
                    if user_id not in self.migrated_users:
                        print(f"   ⚠️  Skipping reminder {reminder_id}: user {user_id} not migrated")
                        continue
                    
                    # Parse time and create scheduled_time
                    scheduled_time = datetime.utcnow()
                    if time:
                        try:
                            # Try to parse time (HH:MM format)
                            hour, minute = map(int, time.split(':'))
                            scheduled_time = scheduled_time.replace(hour=hour, minute=minute, second=0, microsecond=0)
                        except:
                            pass
                    
                    # Create reminder in MongoDB
                    reminder = Reminder(
                        user_id=user_id,
                        title=f"Reminder: {text[:50]}...",
                        message=text,
                        reminder_type="general",
                        scheduled_time=scheduled_time,
                        reminder_time=time,
                        status="scheduled"
                    )
                    
                    await reminder.save()
                    
                    # Update created_at timestamp
                    if created_at:
                        reminder.created_at = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
                        await reminder.save()
                    
                    print(f"   ✅ Migrated reminder: {reminder_id}")
                    self.migrated_reminders.add(str(reminder.id))
                    migrated_count += 1
                    
                except Exception as e:
                    print(f"   ❌ Failed to migrate reminder {reminder_id}: {e}")
            
            conn.close()
            print(f"✅ Migrated {migrated_count} reminders")
            return migrated_count
            
        except sqlite3.OperationalError:
            print("   ℹ️  No reminders table found in SQLite")
            conn.close()
            return 0
    
    async def create_sample_data(self) -> None:
        """Create sample data for testing."""
        print("\n🧪 Creating sample data...")
        
        # Create sample user
        sample_user = await user_repository.create_user(
            user_id="sample_user",
            username="sample_user",
            email="sample@example.com",
            profile=UserProfile(
                first_name="Sample",
                last_name="User",
                medical_conditions=["Diabetes", "Hypertension"],
                allergies=["Penicillin"]
            )
        )
        
        # Add notification preferences
        await sample_user.update_notification_preferences(
            email_address="sample@example.com",
            enable_email=True,
            enable_local_voice=True
        )
        
        # Create sample prescription
        sample_medications = [
            ExtractedMedication(
                name="Metformin",
                dosage="500mg",
                frequency="twice daily",
                instructions="Take with food",
                confidence=0.9
            ),
            ExtractedMedication(
                name="Lisinopril",
                dosage="10mg",
                frequency="once daily",
                instructions="Take in the morning",
                confidence=0.8
            )
        ]
        
        sample_prescription = await prescription_repository.create_prescription(
            user_id="sample_user",
            image_path="sample_prescription.jpg",
            image_filename="sample_prescription.jpg",
            extracted_text="Sample prescription text with medications...",
            medications=sample_medications,
            doctor_name="Dr. Smith",
            prescription_date="2024-01-15",
            confidence_score=0.85
        )
        
        # Create sample reminder
        sample_reminder = Reminder(
            user_id="sample_user",
            title="Take Morning Medication",
            message="Remember to take your Metformin with breakfast",
            reminder_type="medication",
            scheduled_time=datetime.utcnow().replace(hour=8, minute=0, second=0, microsecond=0),
            reminder_time="08:00",
            status="scheduled"
        )
        await sample_reminder.save()
        
        print("   ✅ Created sample user, prescription, and reminder")
    
    async def run_migration(self, create_samples: bool = False) -> Dict[str, int]:
        """Run the complete migration process."""
        print("🚀 Starting SQLite to MongoDB migration...")
        
        # Initialize MongoDB
        if not await self.initialize_mongodb():
            raise Exception("Failed to connect to MongoDB")
        
        # Run migrations
        results = {
            "users": 0,
            "prescriptions": 0,
            "reminders": 0
        }
        
        try:
            results["users"] = await self.migrate_users()
            results["prescriptions"] = await self.migrate_prescriptions()
            results["reminders"] = await self.migrate_reminders()
            
            if create_samples:
                await self.create_sample_data()
            
            print(f"\n🎉 Migration completed successfully!")
            print(f"   👥 Users migrated: {results['users']}")
            print(f"   📄 Prescriptions migrated: {results['prescriptions']}")
            print(f"   ⏰ Reminders migrated: {results['reminders']}")
            
        except Exception as e:
            print(f"\n❌ Migration failed: {e}")
            raise
        
        finally:
            await mongodb.close_mongo_connection()
        
        return results


async def main():
    """Main migration function."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Migrate MediAssist data from SQLite to MongoDB")
    parser.add_argument("--sqlite-db", default="mediassist.db", help="Path to SQLite database file")
    parser.add_argument("--create-samples", action="store_true", help="Create sample data for testing")
    parser.add_argument("--force", action="store_true", help="Force migration even if MongoDB is not configured")
    
    args = parser.parse_args()
    
    # Check if MongoDB is configured
    if not os.getenv("MONGODB_URL") and not args.force:
        print("⚠️  MongoDB not configured. Set MONGODB_URL environment variable or use --force")
        print("   Example: export MONGODB_URL='mongodb://localhost:27017'")
        return
    
    migrator = SQLiteToMongoMigrator(args.sqlite_db)
    
    try:
        results = await migrator.run_migration(create_samples=args.create_samples)
        
        print(f"\n📊 Migration Summary:")
        print(f"   Total users: {results['users']}")
        print(f"   Total prescriptions: {results['prescriptions']}")
        print(f"   Total reminders: {results['reminders']}")
        
        if results['users'] > 0:
            print(f"\n✅ Migration successful! You can now use MongoDB with MediAssist.")
            print(f"   Make sure to set MONGODB_URL in your .env file if you haven't already.")
        
    except Exception as e:
        print(f"❌ Migration failed: {e}")
        return 1
    
    return 0


if __name__ == "__main__":
    exit(asyncio.run(main()))
