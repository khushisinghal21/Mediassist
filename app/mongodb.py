"""
MongoDB Configuration and Connection Setup for MediAssist
"""

import os
import asyncio
from typing import Optional

from motor.motor_asyncio import AsyncIOMotorClient
from beanie import init_beanie

from app.config import get_settings
from app.models.prescription import Prescription
from app.models.user import User
from app.models.medication import Medication
from app.models.reminder import Reminder


class MongoDB:
    """MongoDB connection and initialization manager."""
    
    client: Optional[AsyncIOMotorClient] = None
    database = None
    
    @classmethod
    async def connect_to_mongo(cls):
        """Create database connection."""
        settings = get_settings()
        
        # Determine MongoDB URL
        connection_string = settings.mongodb_url or "mongodb://localhost:27017"
        
        print(f"[MongoDB] Connecting to MongoDB at {connection_string}")
        
        try:
            # Use configured DB name or fallback
            database_name = settings.mongodb_database or "mediassist"
            
            # Fix Atlas connection strings
            if connection_string.startswith("mongodb+srv://"):

                if "?" not in connection_string:
                    connection_string += "?retryWrites=true&w=majority&ssl=true&tlsAllowInvalidCertificates=false"
                else:
                    if "retryWrites" not in connection_string:
                        connection_string += "&retryWrites=true"
                    if "w=majority" not in connection_string:
                        connection_string += "&w=majority"
                    if "ssl=" not in connection_string:
                        connection_string += "&ssl=true"

            print(f"[MongoDB] Attempting connection with timeout 10s...")

            cls.client = AsyncIOMotorClient(
                connection_string,
                serverSelectionTimeoutMS=10000,
                connectTimeoutMS=10000,
                socketTimeoutMS=10000,
            )

            # 🔥 Test actual connectivity
            print("[MongoDB] Testing connection...")

            try:
                await asyncio.wait_for(
                    cls.client.admin.command("ping"),
                    timeout=10.0
                )
            except asyncio.TimeoutError:
                if cls.client:
                    cls.client.close()
                raise

            print("[MongoDB] ✅ Successfully connected!")

            # Initialize DB
            cls.database = cls.client[database_name]

            print(f"[MongoDB] Initializing Beanie for DB '{database_name}'...")
            await init_beanie(
                database=cls.database,
                document_models=[Prescription, User, Medication, Reminder]
            )
            
            print(f"[MongoDB] ✅ Database '{database_name}' ready!")
            return True

        except asyncio.TimeoutError:
            print("[MongoDB] ❌ Connection timeout - MongoDB not responding")
            import traceback; traceback.print_exc()
            return False

        except Exception as e:
            print("[MongoDB] ❌ Failed to connect to MongoDB")
            print(f"[MongoDB] Error: {type(e).__name__} - {e}")
            import traceback; traceback.print_exc()

            # Helpful hints
            msg = str(e).lower()
            if "auth" in msg:
                print("[MongoDB] 💡 Check MongoDB username/password")
            elif "timeout" in msg or "timed" in msg:
                print("[MongoDB] 💡 MongoDB server unreachable / IP not whitelisted")
            elif "dns" in msg:
                print("[MongoDB] 💡 Invalid MongoDB Atlas connection string")
            elif "ssl" in msg or "tls" in msg:
                print("[MongoDB] 💡 Ensure Atlas SSL settings are correct")

            return False
    
    @classmethod
    async def close_mongo_connection(cls):
        """Close database connection."""
        if cls.client:
            cls.client.close()
            print("[MongoDB] MongoDB connection closed.")


# Global MongoDB instance
mongodb = MongoDB()


async def get_database():
    """Get the MongoDB database instance."""
    return mongodb.database


async def get_client():
    """Get the MongoDB client instance."""
    return mongodb.client
