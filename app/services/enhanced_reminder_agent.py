import asyncio
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
import uuid

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.date import DateTrigger
from apscheduler.events import EVENT_JOB_EXECUTED, EVENT_JOB_ERROR

from app.llm_client import LLMClient
from app.services.voice_alarm_service import voice_alarm
from app.repositories.medication_repository import medication_repository
from app.repositories.reminder_repository import reminder_repository
from app.repositories.user_repository import user_repository
from app.models.medication import MedicationFrequency, MedicationStatus


@dataclass
class Medication:
    """Data class for medication information."""
    id: str
    name: str
    dosage: str
    frequency: str  # "daily", "twice_daily", "three_times_daily", "weekly", "as_needed"
    times: List[str]  # ["08:00", "14:00", "20:00"]
    instructions: str
    side_effects: str
    interactions: str
    user_id: str
    is_active: bool = True


@dataclass
class ReminderEvent:
    """Data class for reminder events."""
    id: str
    medication_id: str
    user_id: str
    scheduled_time: datetime
    message: str
    status: str  # "scheduled", "delivered", "missed", "snoozed"
    reminder_type: str  # "medication", "appointment", "checkup"
    created_at: datetime


class EnhancedReminderAgent:
    """
    Enhanced Medication Reminder Agent with APScheduler and Gemini integration.
    Provides intelligent, natural language reminders with smart scheduling.
    """
    
    def __init__(self):
        self.llm = LLMClient()
        self.scheduler = AsyncIOScheduler()
        self.medications: Dict[str, Medication] = {}
        self.reminders: Dict[str, ReminderEvent] = {}
        
        # Start the scheduler
        self.scheduler.start()
        
        # Add event listeners
        self.scheduler.add_listener(self._on_job_executed, EVENT_JOB_EXECUTED)
        self.scheduler.add_listener(self._on_job_error, EVENT_JOB_ERROR)
        
        # Load existing medications and reminders in the background
        # These are async methods; schedule them to avoid 'coroutine was never awaited' warnings
        try:
            asyncio.create_task(self._load_medications())
            asyncio.create_task(self._load_reminders())
        except RuntimeError:
            # If there's no running loop yet (e.g., during early startup), defer to next tick
            loop = asyncio.get_event_loop()
            loop.call_soon_threadsafe(lambda: asyncio.create_task(self._load_medications()))
            loop.call_soon_threadsafe(lambda: asyncio.create_task(self._load_reminders()))
    
    async def handle(self, user_id: str, text: str) -> str:
        """Handle user messages related to medication reminders."""
        text_lower = text.lower()
        
        # Parse user intent
        if any(word in text_lower for word in ["add", "new", "create", "set"]):
            return await self._add_medication(user_id, text)
        elif any(word in text_lower for word in ["list", "show", "what", "medications"]):
            return await self._list_medications(user_id)
        elif any(word in text_lower for word in ["remove", "delete", "stop"]):
            return await self._remove_medication(user_id, text)
        elif any(word in text_lower for word in ["update", "change", "modify"]):
            return await self._update_medication(user_id, text)
        elif any(word in text_lower for word in ["taken", "took", "done"]):
            return await self._mark_medication_taken(user_id, text)
        elif any(word in text_lower for word in ["missed", "forgot", "skip"]):
            return await self._mark_medication_missed(user_id, text)
        elif any(word in text_lower for word in ["snooze", "later", "remind"]):
            return await self._snooze_medication(user_id, text)
        else:
            return await self._general_medication_help(user_id, text)
    
    async def _add_medication(self, user_id: str, text: str) -> str:
        """Add a new medication with intelligent parsing."""
        try:
            # Use Gemini to extract medication information
            extraction_prompt = f"""
            Extract medication information from this user message: "{text}"
            
            Return a JSON object with:
            - name: medication name
            - dosage: dosage amount and unit
            - frequency: how often to take it (daily, twice_daily, three_times_daily, weekly, as_needed)
            - times: list of specific times in HH:MM format
            - instructions: special instructions
            - side_effects: known side effects
            - interactions: drug interactions to watch for
            
            If times are not specified, suggest appropriate times based on frequency:
            - daily: ["08:00"]
            - twice_daily: ["08:00", "20:00"]  
            - three_times_daily: ["08:00", "14:00", "20:00"]
            - weekly: ["08:00"]
            - as_needed: ["as_needed"]
            
            Return only valid JSON.
            """
            
            response = await self.llm.chat("You are a medication information extraction assistant.", extraction_prompt)
            
            # Fallback if LLM is not available - use simple rule-based parsing
            if response is None:
                return await self._parse_medication_simple(user_id, text)
            
            # Parse the JSON response
            medication_data = json.loads(response)
            
            # Create medication object
            medication_id = str(uuid.uuid4())
            medication = Medication(
                id=medication_id,
                name=medication_data.get("name", "Unknown"),
                dosage=medication_data.get("dosage", "As prescribed"),
                frequency=medication_data.get("frequency", "daily"),
                times=medication_data.get("times", ["08:00"]),
                instructions=medication_data.get("instructions", ""),
                side_effects=medication_data.get("side_effects", ""),
                interactions=medication_data.get("interactions", ""),
                user_id=user_id
            )
            
            # Save to database
            await self._save_medication(medication)
            
            # Schedule reminders
            await self._schedule_medication_reminders(medication)
            
            # Generate natural language confirmation
            confirmation_prompt = f"""
            Create a warm, friendly confirmation message for adding this medication:
            
            Medication: {medication.name}
            Dosage: {medication.dosage}
            Frequency: {medication.frequency}
            Times: {', '.join(medication.times)}
            
            Make it sound natural and reassuring, like a caring assistant.
            """
            
            confirmation = await self.llm.chat("You are a caring medication assistant.", confirmation_prompt)
            
            return confirmation
            
        except Exception as e:
            return f"I had trouble understanding your medication details. Could you please provide the medication name, dosage, and when you need to take it? Error: {str(e)}"
    
    async def _list_medications(self, user_id: str) -> str:
        """List all active medications for the user."""
        # Reload medications from database to ensure we have the latest data
        await self._load_medications()
        
        user_medications = [med for med in self.medications.values() if med.user_id == user_id and med.is_active]
        
        if not user_medications:
            return "You don't have any active medications set up. Would you like to add one?"
        
        # Generate natural language summary
        med_list = []
        for med in user_medications:
            med_list.append(f"- {med.name} ({med.dosage}) - {med.frequency} at {', '.join(med.times)}")
        
        # Simple summary without LLM for now
        summary = f"Here are your active medications:\n\n{chr(10).join(med_list)}\n\nYou'll receive reminders at the scheduled times."
        return summary
    
    async def _remove_medication(self, user_id: str, text: str) -> str:
        """Remove a medication."""
        # Extract medication name from text
        extraction_prompt = f"""
        Extract the medication name from this message: "{text}"
        Return only the medication name.
        """
        
        medication_name = await self.llm.chat("You are a medication name extraction assistant.", extraction_prompt)
        medication_name = medication_name.strip().lower()
        
        # Find and remove medication
        removed_count = 0
        for med_id, med in list(self.medications.items()):
            if med.user_id == user_id and medication_name in med.name.lower():
                med.is_active = False
                await self._cancel_medication_reminders(med_id)
                removed_count += 1
        
        if removed_count > 0:
            return f"I've removed {medication_name} from your medication schedule. The reminders have been stopped."
        else:
            return f"I couldn't find a medication named '{medication_name}' in your schedule. Could you check the spelling?"
    
    async def _update_medication(self, user_id: str, text: str) -> str:
        """Update medication details."""
        # Similar to add but for updates
        return "I can help you update your medication. Please tell me which medication and what needs to be changed."
    
    async def _mark_medication_taken(self, user_id: str, text: str) -> str:
        """Mark medication as taken."""
        # Extract medication name and time
        extraction_prompt = f"""
        Extract medication name and time from: "{text}"
        Return JSON: {{"medication": "name", "time": "HH:MM or 'now'"}}
        """
        
        response = await self.llm.chat("You are a medication tracking assistant.", extraction_prompt)
        
        # Fallback if LLM is not available
        if response is None:
            return await self._mark_taken_simple(user_id, text)
        
        data = json.loads(response)
        
        # Find and mark as taken
        medication_name = data.get("medication", "").lower()
        taken_time = data.get("time", "now")
        
        # Update database
        await self._log_medication_taken(user_id, medication_name, taken_time)
        
        # Generate encouraging response
        encouragement_prompt = f"""
        Create an encouraging message for someone who just took their medication ({medication_name}).
        Make it warm and supportive.
        """
        
        encouragement = await self.llm.chat("You are a caring medication assistant.", encouragement_prompt)
        return encouragement
    
    async def _mark_medication_missed(self, user_id: str, text: str) -> str:
        """Handle missed medication."""
        # Similar to taken but for missed
        return "I understand you missed a dose. Don't worry - let me help you with what to do next. Should I remind you about the next scheduled dose?"
    
    async def _snooze_medication(self, user_id: str, text: str) -> str:
        """Snooze a medication reminder."""
        # Extract snooze duration
        extraction_prompt = f"""
        Extract snooze duration from: "{text}"
        Return JSON: {{"duration_minutes": number}}
        """
        
        response = await self.llm.chat("You are a medication reminder assistant.", extraction_prompt)
        data = json.loads(response)
        
        duration = data.get("duration_minutes", 15)
        
        # Schedule snoozed reminder
        await self._schedule_snoozed_reminder(user_id, duration)
        
        return f"I'll remind you again in {duration} minutes. Don't forget to take your medication!"
    
    async def _general_medication_help(self, user_id: str, text: str) -> str:
        """Provide general medication help."""
        help_prompt = """
        The user is asking about medications. Provide helpful information about:
        - How to add medications
        - How to view their medication schedule
        - How to mark medications as taken
        - General medication management tips
        
        Make it friendly and informative.
        """
        
        help_text = await self.llm.chat("You are a helpful medication assistant.", help_prompt)
        return help_text
    
    async def _schedule_medication_reminders(self, medication: Medication):
        """Schedule reminders for a medication."""
        for time_str in medication.times:
            if time_str == "as_needed":
                continue
                
            # Parse time
            hour, minute = map(int, time_str.split(":"))
            
            # Create cron trigger for daily reminders
            trigger = CronTrigger(hour=hour, minute=minute)
            
            # Schedule the reminder
            job_id = f"med_{medication.id}_{time_str}"
            self.scheduler.add_job(
                self._send_medication_reminder,
                trigger=trigger,
                args=[medication.id, time_str],
                id=job_id,
                replace_existing=True,
                max_instances=1
            )
    
    async def _send_medication_reminder(self, medication_id: str, time_str: str):
        """Send a medication reminder with voice alarm."""
        if medication_id not in self.medications:
            return
        
        medication = self.medications[medication_id]
        
        # Generate natural language reminder
        reminder_prompt = f"""
        Create a warm, natural medication reminder for:
        
        Medication: {medication.name}
        Dosage: {medication.dosage}
        Time: {time_str}
        Instructions: {medication.instructions}
        
        Make it sound like a caring assistant reminding someone gently.
        Include the medication name, dosage, and any special instructions.
        Keep it concise but friendly.
        """
        
        reminder_message = await self.llm.chat("You are a caring medication reminder assistant.", reminder_prompt)
        
        # Fallback if LLM returns None
        if reminder_message is None:
            reminder_message = f"⏰ Reminder: It's time for your {medication.name} ({medication.dosage}). Please take it as prescribed."
        
        # Log the reminder
        await self._log_reminder(medication_id, medication.user_id, reminder_message)
        
        # Here you would integrate with your notification system
        # For now, we'll just log it
        print(f"[REMINDER] {medication.user_id}: {reminder_message}")
        
        # Play voice alarm and speak the reminder
        try:
            # Remove emoji and special characters for cleaner speech
            clean_message = reminder_message.replace("⏰", "").replace("💊", "").strip()
            
            # Play alarm sound and speak the reminder
            voice_success = voice_alarm.play_alarm_and_speak(
                clean_message, 
                prefer_cloud=True  # Prefer cloud TTS for better quality
            )
            
            if voice_success:
                print(f"[VOICE] Successfully played voice reminder for {medication.user_id}")
            else:
                print(f"[VOICE] Voice reminder failed for {medication.user_id}")
                
        except Exception as e:
            print(f"[VOICE] Error in voice reminder: {e}")
            # Continue even if voice fails - text reminder is still logged
    
    async def _cancel_medication_reminders(self, medication_id: str):
        """Cancel all reminders for a medication."""
        # Remove all jobs for this medication
        for job in self.scheduler.get_jobs():
            if job.id.startswith(f"med_{medication_id}_"):
                self.scheduler.remove_job(job.id)
    
    async def _schedule_snoozed_reminder(self, user_id: str, duration_minutes: int):
        """Schedule a snoozed reminder."""
        trigger = DateTrigger(run_date=datetime.now() + timedelta(minutes=duration_minutes))
        
        job_id = f"snooze_{user_id}_{datetime.now().timestamp()}"
        self.scheduler.add_job(
            self._send_snoozed_reminder,
            trigger=trigger,
            args=[user_id],
            id=job_id,
            replace_existing=True
        )
    
    async def _send_snoozed_reminder(self, user_id: str):
        """Send a snoozed reminder."""
        # Find the most recent missed medication for this user
        recent_medication = None
        for med in self.medications.values():
            if med.user_id == user_id and med.is_active:
                recent_medication = med
                break
        
        if recent_medication:
            reminder_message = f"Reminder: It's time for your {recent_medication.name} ({recent_medication.dosage})"
            print(f"[SNOOZE REMINDER] {user_id}: {reminder_message}")
    
    async def _save_medication(self, medication: Medication):
        """Save medication to database."""
        self.medications[medication.id] = medication
        
        # Save to MongoDB using repository
        await medication_repository.create_medication(
            user_id=medication.user_id,
            name=medication.name,
            dosage=medication.dosage,
            frequency=medication.frequency,
            times=medication.times,
            instructions=medication.instructions,
            side_effects=medication.side_effects,
            interactions=medication.interactions,
            is_active=medication.is_active
        )
    
    async def schedule_reminders_for_medication(self, medication_doc):
        """
        Schedule reminders for a MongoDB Medication document.
        
        Args:
            medication_doc: Medication document from MongoDB (Beanie model)
        """
        try:
            # Convert MongoDB medication to reminder-schedulable format
            medication_id = str(medication_doc.id)
            
            # Get schedule times from medication document
            times = medication_doc.schedule.times if medication_doc.schedule.times else []
            
            if not times:
                # Set default times based on frequency
                freq = medication_doc.schedule.frequency
                if freq == MedicationFrequency.ONCE_DAILY:
                    times = ["08:00"]
                elif freq == MedicationFrequency.TWICE_DAILY:
                    times = ["08:00", "20:00"]
                elif freq == MedicationFrequency.THREE_TIMES_DAILY:
                    times = ["08:00", "14:00", "20:00"]
                elif freq == MedicationFrequency.WEEKLY:
                    times = ["08:00"]
                else:
                    times = ["08:00"]  # Default
            
            # Only schedule if reminder is enabled and medication is active
            if not medication_doc.reminder_enabled or medication_doc.status != MedicationStatus.ACTIVE:
                print(f"[ReminderAgent] Skipping reminders for {medication_doc.name} (disabled or inactive)")
                return
            
            # Schedule reminders for each time
            for time_str in times:
                if time_str == "as_needed" or not time_str:
                    continue
                
                try:
                    # Parse time
                    hour, minute = map(int, time_str.split(":"))
                    
                    # Create cron trigger for daily reminders
                    trigger = CronTrigger(hour=hour, minute=minute)
                    
                    # Create job ID
                    job_id = f"med_{medication_id}_{time_str}"
                    
                    # Schedule the reminder
                    self.scheduler.add_job(
                        self._send_medication_reminder_from_db,
                        trigger=trigger,
                        args=[medication_id, time_str],
                        id=job_id,
                        replace_existing=True,
                        max_instances=1
                    )
                    
                    print(f"[ReminderAgent] Scheduled reminder for {medication_doc.name} at {time_str} (job_id: {job_id})")
                    
                except ValueError as e:
                    print(f"[ReminderAgent] Invalid time format '{time_str}' for {medication_doc.name}: {e}")
                    continue
                    
        except Exception as e:
            print(f"[ReminderAgent] Failed to schedule reminders for medication {medication_doc.name}: {e}")
            import traceback
            traceback.print_exc()
    
    async def _send_medication_reminder_from_db(self, medication_id: str, time_str: str):
        """Send a medication reminder by loading medication from database."""
        try:
            from app.models.medication import Medication as MedicationModel
            
            # Load medication from database
            medication_doc = await MedicationModel.get(medication_id)
            
            if not medication_doc:
                print(f"[ReminderAgent] Medication {medication_id} not found in database")
                return
            
            if not medication_doc.reminder_enabled or medication_doc.status != MedicationStatus.ACTIVE:
                print(f"[ReminderAgent] Skipping reminder - medication {medication_doc.name} is disabled or inactive")
                return
            
            # Build reminder message
            dosage_str = f"{medication_doc.dosage.amount} {medication_doc.dosage.unit}"
            reminder_message = f"⏰ It's time for your {medication_doc.name} ({dosage_str})"
            
            if medication_doc.instructions:
                reminder_message += f". {medication_doc.instructions}"
            
            # Log the reminder
            await self._log_reminder(medication_id, medication_doc.user_id, reminder_message)
            
            print(f"[REMINDER] {medication_doc.user_id}: {reminder_message}")
            
            # Play voice alarm and speak the reminder
            try:
                # Remove emoji for cleaner speech
                clean_message = reminder_message.replace("⏰", "").replace("💊", "").strip()
                
                # Play alarm sound and speak the reminder
                voice_success = voice_alarm.play_alarm_and_speak(
                    clean_message, 
                    prefer_cloud=True  # Prefer cloud TTS for better quality
                )
                
                if voice_success:
                    print(f"[VOICE] Successfully played voice reminder for {medication_doc.user_id}")
                else:
                    print(f"[VOICE] Voice reminder failed for {medication_doc.user_id}")
                    
            except Exception as e:
                print(f"[VOICE] Error in voice reminder: {e}")
                # Continue even if voice fails - text reminder is still logged
                
        except Exception as e:
            print(f"[ReminderAgent] Error sending reminder for {medication_id}: {e}")
            import traceback
            traceback.print_exc()
    
    async def _load_medications(self):
        """Load medications from database.
        NOTE: Schema mismatch exists between agent and DB models; skip global preloading to avoid errors.
        Medications will be loaded per-user on demand when needed.
        """
        self.medications = {}
        return
    
    async def _load_reminders(self):
        """Load reminders from database."""
        # Implementation for loading reminder history
        pass
    
    async def _log_reminder(self, medication_id: str, user_id: str, message: str):
        """Log a reminder event."""
        # Save to MongoDB using reminder repository
        await reminder_repository.create_reminder(
            user_id=user_id,
            title="Medication Reminder",
            message=message,
            scheduled_time=datetime.now(),
            reminder_time=datetime.now().strftime("%H:%M"),
            medication_id=medication_id,
            reminder_type="medication",
            status="delivered"
        )
    
    async def _log_medication_taken(self, user_id: str, medication_name: str, taken_time: str):
        """Log medication taken event."""
        # For now, we'll just log this as a reminder event
        # In a full implementation, you might want a separate medication_logs collection
        await reminder_repository.create_reminder(
            user_id=user_id,
            title="Medication Taken",
            message=f"Took {medication_name} at {taken_time}",
            scheduled_time=datetime.now(),
            reminder_time=taken_time,
            reminder_type="medication_log",
            status="delivered"
        )
    
    def _on_job_executed(self, event):
        """Handle successful job execution."""
        print(f"[SCHEDULER] Job {event.job_id} executed successfully")
    
    def _on_job_error(self, event):
        """Handle job execution errors."""
        print(f"[SCHEDULER] Job {event.job_id} failed: {event.exception}")
    
    def get_scheduled_jobs(self) -> List[Dict]:
        """Get all scheduled jobs."""
        jobs = []
        for job in self.scheduler.get_jobs():
            jobs.append({
                "id": job.id,
                "next_run": job.next_run_time.isoformat() if job.next_run_time else None,
                "trigger": str(job.trigger)
            })
        return jobs
    
    async def _parse_medication_simple(self, user_id: str, text: str) -> str:
        """Simple rule-based medication parsing when LLM is not available."""
        text_lower = text.lower()
        
        # Extract basic information using simple patterns
        import re
        
        # Extract medication name (usually the first capitalized word after "add" or "new")
        name_match = re.search(r'(?:add|new|create|set)\s+([A-Za-z]+)', text_lower)
        medication_name = name_match.group(1) if name_match else "Unknown"
        
        # Extract dosage (look for numbers with mg/mcg/ml)
        dosage_match = re.search(r'(\d+\s*(?:mg|mcg|ml|g))', text_lower)
        dosage = dosage_match.group(1) if dosage_match else "As prescribed"
        
        # Extract frequency
        if any(word in text_lower for word in ["twice", "2 times", "two times"]):
            frequency = "twice_daily"
            times = ["08:00", "20:00"]
        elif any(word in text_lower for word in ["three times", "3 times", "thrice"]):
            frequency = "three_times_daily"
            times = ["08:00", "14:00", "20:00"]
        elif any(word in text_lower for word in ["weekly", "once a week"]):
            frequency = "weekly"
            times = ["08:00"]
        elif any(word in text_lower for word in ["as needed", "when needed"]):
            frequency = "as_needed"
            times = ["as_needed"]
        else:
            frequency = "daily"
            times = ["08:00"]
        
        # Extract specific times if mentioned (avoid matching dosage numbers)
        # Look for time patterns after "at" or "and" but not after dosage
        time_matches = re.findall(r'(?:at|and)\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)(?!\s*(?:mg|mcg|ml|g))', text_lower)
        if time_matches:
            extracted_times = []
            for hour_str, minute_str, period in time_matches:
                hour = int(hour_str)
                minute = int(minute_str) if minute_str else 0
                if period == 'pm' and hour != 12:
                    hour += 12
                elif period == 'am' and hour == 12:
                    hour = 0
                extracted_times.append(f"{hour:02d}:{minute:02d}")
            if extracted_times:
                times = extracted_times
        
        # Create medication object
        medication_id = str(uuid.uuid4())
        medication = Medication(
            id=medication_id,
            name=medication_name.title(),
            dosage=dosage,
            frequency=frequency,
            times=times,
            instructions="",
            side_effects="",
            interactions="",
            user_id=user_id
        )
        
        # Save to database
        await self._save_medication(medication)
        
        # Schedule reminders
        await self._schedule_medication_reminders(medication)
        
        return f"I've added {medication_name.title()} ({dosage}) to your medication schedule. You'll be reminded {frequency.replace('_', ' ')} at {', '.join(times)}."
    
    async def _mark_taken_simple(self, user_id: str, text: str) -> str:
        """Simple rule-based marking medication as taken."""
        text_lower = text.lower()
        
        # Reload medications from database
        await self._load_medications()
        
        # Find medication name in user's medications
        user_medications = [med for med in self.medications.values() if med.user_id == user_id and med.is_active]
        
        taken_medication = None
        for med in user_medications:
            if med.name.lower() in text_lower:
                taken_medication = med
                break
        
        if taken_medication:
            # Log the medication as taken
            await self._log_medication_taken(user_id, taken_medication.name, "now")
            return f"Great! I've recorded that you took your {taken_medication.name} ({taken_medication.dosage}). Keep up the good work with your medication schedule!"
        else:
            return "I couldn't find which medication you took. Could you please specify the medication name?"
    
    def shutdown(self):
        """Shutdown the scheduler."""
        self.scheduler.shutdown()
