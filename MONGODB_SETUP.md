# MongoDB Setup Guide for MediAssist

## Overview

MediAssist now supports MongoDB as the primary database, providing better scalability, flexibility, and performance for managing user data, prescriptions, medications, and reminders.

## Features

### 🗄️ **MongoDB Integration**
- **Document-based storage** for flexible data modeling
- **Async/await support** with Motor and Beanie
- **Automatic indexing** for optimal query performance
- **Data validation** with Pydantic models
- **Migration support** from SQLite

### 📊 **Data Models**
- **User Management**: Profiles, preferences, health metrics
- **Prescription Processing**: OCR results, medication extraction
- **Medication Tracking**: Dosages, schedules, adherence
- **Reminder System**: Notifications, scheduling, status tracking

## Installation

### 1. Install MongoDB

#### macOS (using Homebrew)
```bash
# Install MongoDB Community Edition
brew tap mongodb/brew
brew install mongodb-community

# Start MongoDB service
brew services start mongodb/brew/mongodb-community

# Verify installation
mongosh --version
```

#### Ubuntu/Debian
```bash
# Import MongoDB public key
wget -qO - https://www.mongodb.org/static/pgp/server-7.0.asc | sudo apt-key add -

# Add MongoDB repository
echo "deb [ arch=amd64,arm64 ] https://repo.mongodb.org/apt/ubuntu jammy/mongodb-org/7.0 multiverse" | sudo tee /etc/apt/sources.list.d/mongodb-org-7.0.list

# Install MongoDB
sudo apt-get update
sudo apt-get install -y mongodb-org

# Start MongoDB service
sudo systemctl start mongod
sudo systemctl enable mongod
```

#### Windows
1. Download MongoDB Community Server from: https://www.mongodb.com/try/download/community
2. Run the installer and follow the setup wizard
3. MongoDB will start automatically as a Windows service

#### Docker (Alternative)
```bash
# Run MongoDB in Docker
docker run -d --name mongodb \
  -p 27017:27017 \
  -e MONGO_INITDB_ROOT_USERNAME=admin \
  -e MONGO_INITDB_ROOT_PASSWORD=password \
  mongo:7.0

# Or with persistent storage
docker run -d --name mongodb \
  -p 27017:27017 \
  -v mongodb_data:/data/db \
  mongo:7.0
```

### 2. Install Python Dependencies

```bash
# Install MongoDB dependencies
pip install -r requirements.txt
```

The following packages are automatically installed:
- `motor==3.3.2` - Async MongoDB driver
- `pymongo==4.6.1` - MongoDB Python driver
- `beanie==1.24.1` - ODM (Object Document Mapper) for MongoDB

### 3. Configure Environment Variables

Create or update your `.env` file:

```bash
# MongoDB Configuration
MONGODB_URL=mongodb://localhost:27017
MONGODB_DATABASE=mediassist

# For MongoDB with authentication
MONGODB_URL=mongodb://username:password@localhost:27017/mediassist

# For MongoDB Atlas (cloud)
MONGODB_URL=mongodb+srv://username:password@cluster.mongodb.net/mediassist
```

## Database Schema

### User Document
```javascript
{
  "_id": ObjectId,
  "user_id": "alice",
  "username": "alice_smith",
  "email": "alice@example.com",
  "profile": {
    "first_name": "Alice",
    "last_name": "Smith",
    "date_of_birth": "1950-01-01T00:00:00Z",
    "medical_conditions": ["Diabetes", "Hypertension"],
    "allergies": ["Penicillin"]
  },
  "notifications": {
    "enable_local_voice": true,
    "enable_twilio_calls": false,
    "enable_email": true,
    "phone_number": "+1234567890",
    "email_address": "alice@example.com"
  },
  "is_active": true,
  "created_at": "2024-01-01T00:00:00Z",
  "updated_at": "2024-01-01T00:00:00Z"
}
```

### Prescription Document
```javascript
{
  "_id": ObjectId,
  "user_id": "alice",
  "image_path": "app/static/uploads/prescriptions/prescription.jpg",
  "image_filename": "prescription.jpg",
  "extracted_text": "Dr. Smith prescribed...",
  "medications": [
    {
      "name": "Metformin",
      "dosage": "500mg",
      "frequency": "twice daily",
      "instructions": "Take with food",
      "confidence": 0.9
    }
  ],
  "doctor_name": "Dr. Smith",
  "prescription_date": "2024-01-15",
  "confidence_score": 0.85,
  "is_processed": true,
  "created_at": "2024-01-15T10:30:00Z"
}
```

### Medication Document
```javascript
{
  "_id": ObjectId,
  "user_id": "alice",
  "name": "Metformin",
  "generic_name": "Metformin HCl",
  "dosage": {
    "amount": 500,
    "unit": "mg",
    "form": "tablet"
  },
  "schedule": {
    "frequency": "twice_daily",
    "times": ["08:00", "20:00"],
    "days_of_week": [0, 1, 2, 3, 4, 5, 6]
  },
  "prescribed_for": "Diabetes",
  "doctor_name": "Dr. Smith",
  "status": "active",
  "start_date": "2024-01-15T00:00:00Z",
  "reminder_enabled": true,
  "adherence_rate": 0.95
}
```

### Reminder Document
```javascript
{
  "_id": ObjectId,
  "user_id": "alice",
  "title": "Take Morning Medication",
  "message": "Remember to take your Metformin",
  "reminder_type": "medication",
  "scheduled_time": "2024-01-15T08:00:00Z",
  "reminder_time": "08:00",
  "status": "scheduled",
  "priority": "high",
  "medication_id": ObjectId,
  "notification_methods": ["local_voice", "email"],
  "delivery_attempts": 0
}
```

## Migration from SQLite

### Automatic Migration
```bash
# Run migration script
python migrate_to_mongodb.py

# With sample data
python migrate_to_mongodb.py --create-samples

# Force migration without MongoDB URL
python migrate_to_mongodb.py --force
```

### Manual Migration
1. **Export SQLite data**:
   ```bash
   # Export reminders
   sqlite3 mediassist.db "SELECT * FROM reminders;" > reminders.csv
   
   # Export prescriptions (if exists)
   sqlite3 mediassist.db "SELECT * FROM prescriptions;" > prescriptions.csv
   ```

2. **Import to MongoDB**:
   ```bash
   # Use the migration script or import manually
   python migrate_to_mongodb.py
   ```

## Usage Examples

### Python API Usage

#### User Operations
```python
from app.repositories.user_repository import user_repository

# Create user
user = await user_repository.create_user(
    user_id="alice",
    username="alice_smith",
    email="alice@example.com"
)

# Find user
user = await user_repository.find_by_user_id("alice")

# Update notification preferences
await user_repository.update_notification_preferences(
    user_id="alice",
    phone_number="+1234567890",
    enable_twilio_calls=True
)
```

#### Prescription Operations
```python
from app.repositories.prescription_repository import prescription_repository

# Create prescription
prescription = await prescription_repository.create_prescription(
    user_id="alice",
    image_path="prescription.jpg",
    image_filename="prescription.jpg",
    extracted_text="Dr. Smith prescribed...",
    medications=[...],
    confidence_score=0.85
)

# Find user prescriptions
prescriptions = await prescription_repository.find_by_user_id("alice")

# Get statistics
stats = await prescription_repository.get_user_stats("alice")
```

#### Direct Model Usage
```python
from app.models.user import User
from app.models.prescription import Prescription

# Create user
user = User(
    user_id="alice",
    username="alice_smith",
    email="alice@example.com"
)
await user.save()

# Find users
users = await User.find_all()

# Create prescription
prescription = Prescription(
    user_id="alice",
    image_path="prescription.jpg",
    image_filename="prescription.jpg"
)
await prescription.save()
```

### MongoDB Shell Commands

#### Connect to MongoDB
```bash
# Connect to local MongoDB
mongosh

# Connect to specific database
mongosh mediassist

# Connect with authentication
mongosh "mongodb://username:password@localhost:27017/mediassist"
```

#### Query Examples
```javascript
// Find all users
db.users.find()

// Find user by ID
db.users.findOne({user_id: "alice"})

// Find prescriptions for a user
db.prescriptions.find({user_id: "alice"})

// Find active medications
db.medications.find({status: "active"})

// Find due reminders
db.reminders.find({
  status: "scheduled",
  scheduled_time: {$lte: new Date()}
})

// Aggregate user statistics
db.prescriptions.aggregate([
  {$match: {user_id: "alice"}},
  {$group: {
    _id: null,
    total: {$sum: 1},
    avg_confidence: {$avg: "$confidence_score"}
  }}
])
```

## Performance Optimization

### Indexes
MongoDB automatically creates indexes for optimal performance:

```javascript
// User indexes
db.users.createIndex({user_id: 1}, {unique: true})
db.users.createIndex({email: 1})

// Prescription indexes
db.prescriptions.createIndex({user_id: 1, created_at: -1})
db.prescriptions.createIndex({confidence_score: -1})

// Medication indexes
db.medications.createIndex({user_id: 1, status: 1})
db.medications.createIndex({reminder_enabled: 1})

// Reminder indexes
db.reminders.createIndex({status: 1, scheduled_time: 1})
db.reminders.createIndex({user_id: 1, status: 1})
```

### Query Optimization
```python
# Use projection to limit returned fields
users = await User.find(User.is_active == True).project({"user_id": 1, "username": 1}).to_list()

# Use pagination for large datasets
prescriptions = await Prescription.find(
    Prescription.user_id == user_id
).skip(offset).limit(limit).to_list()

# Use aggregation for complex queries
pipeline = [
    {"$match": {"user_id": user_id}},
    {"$group": {"_id": "$status", "count": {"$sum": 1}}}
]
results = await Prescription.aggregate(pipeline).to_list()
```

## Backup and Restore

### Backup Database
```bash
# Backup entire database
mongodump --db mediassist --out backup/

# Backup specific collections
mongodump --db mediassist --collection users --out backup/
mongodump --db mediassist --collection prescriptions --out backup/
```

### Restore Database
```bash
# Restore entire database
mongorestore --db mediassist backup/mediassist/

# Restore specific collections
mongorestore --db mediassist --collection users backup/mediassist/users.bson
```

## Security Best Practices

### Authentication
```bash
# Enable authentication
mongosh
use admin
db.createUser({
  user: "admin",
  pwd: "secure_password",
  roles: ["userAdminAnyDatabase", "dbAdminAnyDatabase", "readWriteAnyDatabase"]
})

# Update MongoDB configuration
echo "security:
  authorization: enabled" >> /etc/mongod.conf
```

### Network Security
```bash
# Bind to localhost only (default)
# In /etc/mongod.conf
net:
  bindIp: 127.0.0.1
  port: 27017
```

### Environment Variables
```bash
# Use secure connection strings
export MONGODB_URL="mongodb://username:password@localhost:27017/mediassist?authSource=admin"

# For production
export MONGODB_URL="mongodb+srv://username:password@cluster.mongodb.net/mediassist?retryWrites=true&w=majority"
```

## Troubleshooting

### Common Issues

#### 1. Connection Refused
```bash
# Check if MongoDB is running
brew services list | grep mongodb  # macOS
sudo systemctl status mongod      # Linux

# Start MongoDB
brew services start mongodb/brew/mongodb-community  # macOS
sudo systemctl start mongod                        # Linux
```

#### 2. Authentication Failed
```bash
# Check connection string format
mongodb://username:password@localhost:27017/database?authSource=admin

# Test connection
mongosh "mongodb://username:password@localhost:27017/mediassist"
```

#### 3. Index Errors
```python
# Recreate indexes
from app.mongodb import mongodb
await mongodb.connect_to_mongo()

# Indexes are created automatically by Beanie
```

#### 4. Migration Issues
```bash
# Check SQLite database exists
ls -la mediassist.db

# Run migration with verbose output
python migrate_to_mongodb.py --sqlite-db mediassist.db
```

### Performance Issues

#### Slow Queries
```javascript
// Use explain() to analyze query performance
db.prescriptions.find({user_id: "alice"}).explain("executionStats")

// Check if indexes are being used
db.prescriptions.find({user_id: "alice"}).hint({user_id: 1})
```

#### Memory Usage
```bash
# Monitor MongoDB memory usage
mongosh
db.serverStatus().mem

# Check database size
db.stats()
```

## Production Deployment

### MongoDB Atlas (Recommended)
1. **Create Atlas cluster**: https://cloud.mongodb.com/
2. **Configure network access**: Add your IP addresses
3. **Create database user**: Set username and password
4. **Get connection string**: Copy from Atlas dashboard
5. **Update environment variables**:
   ```bash
   export MONGODB_URL="mongodb+srv://username:password@cluster.mongodb.net/mediassist?retryWrites=true&w=majority"
   ```

### Self-hosted MongoDB
```bash
# Production configuration
# In /etc/mongod.conf
systemLog:
  destination: file
  path: /var/log/mongodb/mongod.log
  logAppend: true

storage:
  dbPath: /var/lib/mongodb
  journal:
    enabled: true

net:
  port: 27017
  bindIp: 127.0.0.1

security:
  authorization: enabled

processManagement:
  timeZoneInfo: /usr/share/zoneinfo
```

## Monitoring and Maintenance

### Health Checks
```python
# Add to your application
@app.get("/health/database")
async def database_health():
    try:
        await mongodb.client.admin.command('ping')
        return {"status": "healthy", "database": "mongodb"}
    except Exception as e:
        return {"status": "unhealthy", "error": str(e)}
```

### Log Monitoring
```bash
# Monitor MongoDB logs
tail -f /var/log/mongodb/mongod.log

# Check for errors
grep -i error /var/log/mongodb/mongod.log
```

### Regular Maintenance
```bash
# Compact database (if needed)
mongosh
use mediassist
db.runCommand({compact: "users"})
db.runCommand({compact: "prescriptions"})

# Update statistics
db.runCommand({collStats: "users"})
db.runCommand({collStats: "prescriptions"})
```

## Support

For issues or questions:
1. Check the troubleshooting section above
2. Review MongoDB documentation: https://docs.mongodb.com/
3. Check Beanie documentation: https://beanie-odm.dev/
4. Verify your connection string and credentials
5. Check MongoDB logs for error messages

## Contributing

To contribute to MongoDB integration:
1. Follow the existing model patterns
2. Add appropriate indexes for new queries
3. Update migration scripts for schema changes
4. Add tests for new functionality
5. Update documentation
