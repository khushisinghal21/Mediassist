from fastapi import APIRouter
from pydantic import BaseModel

from app.services.companion_agent import CompanionAgent
from app.services.enhanced_reminder_agent import EnhancedReminderAgent
from app.services.knowledge_agent import KnowledgeAgent
from app.services.family_connect_agent import FamilyConnectAgent
from app.services.health_monitor_agent import HealthMonitorAgent
from app.services.ml_distress_detector import MLDistressDetector
from app.services.ml_model_monitor import MLModelMonitor
from app.services.realtime_data_collector import RealTimeDataCollector, ContinuousLearningManager
from app.services.voice_alarm_service import voice_alarm


router = APIRouter(prefix="/agents", tags=["agents"])

companion = CompanionAgent()
enhanced_reminder = EnhancedReminderAgent()
knowledge = KnowledgeAgent()
family = FamilyConnectAgent()
health = HealthMonitorAgent()
ml_detector = MLDistressDetector()
ml_monitor = MLModelMonitor()
data_collector = RealTimeDataCollector()
learning_manager = ContinuousLearningManager(ml_detector, data_collector)


class Msg(BaseModel):
    user_id: str
    message: str


@router.post("/companion")
async def companion_chat(req: Msg):
    reply = await companion.handle(req.user_id, req.message)
    return {"reply": reply}


@router.post("/knowledge")
async def knowledge_answer(req: Msg):
    reply = await knowledge.handle(req.user_id, req.message)
    return {"reply": reply}


@router.post("/alert")
async def trigger_alert(req: Msg):
    # Local emergency fallback: loud alarm + TTS
    try:
        voice_alarm.play_alarm_and_speak(
            f"Emergency detected for {req.user_id}. {req.message}. Please seek immediate help.",
            prefer_cloud=False,
        )
    except Exception as e:
        print(f"[Agents] Emergency fallback failed: {e}")
    family.queue_update(req.user_id, "Manual alert triggered from API")
    return {"status": "sent"}


@router.get("/family/{user_id}")
async def list_family_updates(user_id: str):
    return {"updates": family.list_updates(user_id)}


@router.post("/health/score")
async def health_score(req: Msg):
    score = await health.analyze(req.message)
    return {"score": score}


@router.post("/ml/distress")
async def ml_distress_prediction(req: Msg):
    """ML-based distress prediction endpoint."""
    try:
        distress_score, distress_level, confidence = ml_detector.predict(req.message)
        return {
            "distress_score": distress_score,
            "distress_level": distress_level,
            "confidence": confidence,
            "method": "ml"
        }
    except Exception as e:
        # Fallback to rule-based
        score = await health.analyze(req.message)
        return {
            "distress_score": score,
            "distress_level": "Unknown",
            "confidence": 0.5,
            "method": "rule_based",
            "error": str(e)
        }


@router.post("/ml/train")
async def train_ml_model():
    """Train the ML distress detection model."""
    try:
        metrics = ml_detector.train_model()
        return {
            "status": "success",
            "metrics": metrics
        }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }


@router.get("/ml/performance")
async def get_model_performance():
    """Get current ML model performance metrics."""
    try:
        performance = ml_detector.get_model_performance()
        return {
            "status": "success",
            "performance": performance
        }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }


class TrainingSample(BaseModel):
    text: str
    distress_level: str
    distress_score: float
    user_id: str = None


@router.post("/ml/add-sample")
async def add_training_sample(sample: TrainingSample):
    """Add a new training sample to improve the ML model."""
    try:
        ml_detector.add_training_sample(
            sample.text, 
            sample.distress_level, 
            sample.distress_score, 
            sample.user_id
        )
        return {"status": "success", "message": "Training sample added"}
    except Exception as e:
        return {"status": "error", "error": str(e)}


@router.get("/ml/monitor/accuracy")
async def get_prediction_accuracy(days: int = 7):
    """Get prediction accuracy metrics for the last N days."""
    try:
        metrics = ml_monitor.get_prediction_accuracy(days)
        return {"status": "success", "metrics": metrics}
    except Exception as e:
        return {"status": "error", "error": str(e)}


@router.get("/ml/monitor/drift")
async def detect_model_drift():
    """Detect if model performance has drifted."""
    try:
        drift_metrics = ml_monitor.detect_model_drift()
        return {"status": "success", "drift_metrics": drift_metrics}
    except Exception as e:
        return {"status": "error", "error": str(e)}


@router.get("/ml/monitor/report")
async def generate_performance_report(days: int = 30):
    """Generate comprehensive performance report."""
    try:
        report = ml_monitor.generate_performance_report(days)
        return {"status": "success", "report": report}
    except Exception as e:
        return {"status": "error", "error": str(e)}


@router.get("/ml/monitor/recommendations")
async def get_model_recommendations():
    """Get recommendations for model improvement."""
    try:
        recommendations = ml_monitor.get_model_recommendations()
        return {"status": "success", "recommendations": recommendations}
    except Exception as e:
        return {"status": "error", "error": str(e)}


@router.get("/realtime/metrics")
async def get_realtime_metrics():
    """Get real-time data collection metrics."""
    try:
        metrics = data_collector.get_real_time_metrics()
        return {"status": "success", "metrics": metrics}
    except Exception as e:
        return {"status": "error", "error": str(e)}


@router.get("/realtime/interactions")
async def get_recent_interactions(limit: int = 50):
    """Get recent real-time interactions."""
    try:
        interactions = data_collector.get_recent_interactions(limit)
        return {"status": "success", "interactions": interactions}
    except Exception as e:
        return {"status": "error", "error": str(e)}


@router.get("/realtime/feedback-summary")
async def get_feedback_summary(days: int = 7):
    """Get user feedback summary."""
    try:
        summary = data_collector.get_feedback_summary(days)
        return {"status": "success", "summary": summary}
    except Exception as e:
        return {"status": "error", "error": str(e)}


class FeedbackData(BaseModel):
    user_id: str
    text: str
    predicted_level: str
    actual_level: str
    feedback_score: float
    comments: str = ""


@router.post("/realtime/feedback")
async def submit_feedback(feedback: FeedbackData):
    """Submit user feedback on ML predictions."""
    try:
        data_collector.log_feedback(
            feedback.user_id,
            feedback.text,
            feedback.predicted_level,
            feedback.actual_level,
            feedback.feedback_score,
            feedback.comments
        )
        return {"status": "success", "message": "Feedback submitted"}
    except Exception as e:
        return {"status": "error", "error": str(e)}


@router.post("/realtime/retrain")
async def trigger_continuous_learning():
    """Trigger continuous learning retrain."""
    try:
        result = await learning_manager.retrain_if_needed()
        return {"status": "success", "result": result}
    except Exception as e:
        return {"status": "error", "error": str(e)}


@router.get("/realtime/learning-status")
async def get_learning_status():
    """Get continuous learning status."""
    try:
        status = learning_manager.get_learning_status()
        return {"status": "success", "status": status}
    except Exception as e:
        return {"status": "error", "error": str(e)}


@router.post("/medications/reminder")
async def medication_reminder(req: Msg):
    """Enhanced medication reminder endpoint."""
    try:
        reply = await enhanced_reminder.handle(req.user_id, req.message)
        return {"reply": reply}
    except Exception as e:
        return {"reply": f"I had trouble processing your medication request: {str(e)}"}


@router.get("/medications/schedule")
async def get_medication_schedule(user_id: str):
    """Get user's medication schedule."""
    try:
        schedule = await enhanced_reminder._list_medications(user_id)
        return {"schedule": schedule}
    except Exception as e:
        return {"error": str(e)}


@router.get("/medications/jobs")
async def get_scheduled_jobs():
    """Get all scheduled reminder jobs."""
    try:
        jobs = enhanced_reminder.get_scheduled_jobs()
        return {"jobs": jobs}
    except Exception as e:
        return {"error": str(e)}


@router.post("/medications/mark-taken")
async def mark_medication_taken(req: Msg):
    """Mark medication as taken."""
    try:
        reply = await enhanced_reminder._mark_medication_taken(req.user_id, req.message)
        return {"reply": reply}
    except Exception as e:
        return {"reply": f"Error marking medication as taken: {str(e)}"}


@router.post("/medications/snooze")
async def snooze_medication(req: Msg):
    """Snooze a medication reminder."""
    try:
        reply = await enhanced_reminder._snooze_medication(req.user_id, req.message)
        return {"reply": reply}
    except Exception as e:
        return {"reply": f"Error snoozing medication: {str(e)}"}


@router.post("/medications/test-reminder")
async def test_reminder_now():
    """Test reminder system by manually triggering a reminder."""
    try:
        # Manually trigger a test reminder
        await enhanced_reminder._send_medication_reminder("test-medication-id", "20:08")
        return {"reply": "Test reminder triggered! Check the console logs."}
    except Exception as e:
        return {"reply": f"Error triggering test reminder: {str(e)}"}


@router.post("/voice/test-alarm")
async def test_voice_alarm():
    """Test the voice alarm system."""
    try:
        voice_alarm.test_voice_system()
        return {"status": "success", "message": "Voice alarm system test completed! Check console for output."}
    except Exception as e:
        return {"status": "error", "message": f"Voice alarm test failed: {str(e)}"}


@router.post("/voice/speak")
async def speak_text(request: dict):
    """Speak text using TTS."""
    try:
        text = request.get("text", "Hello, this is a test message.")
        prefer_cloud = request.get("prefer_cloud", False)
        
        success = voice_alarm.speak_text(text, prefer_cloud)
        
        if success:
            return {"status": "success", "message": f"Successfully spoke: {text}"}
        else:
            return {"status": "error", "message": "Failed to speak text"}
    except Exception as e:
        return {"status": "error", "message": f"Error speaking text: {str(e)}"}


@router.post("/voice/alarm-and-speak")
async def alarm_and_speak(request: dict):
    """Play alarm sound and speak text."""
    try:
        text = request.get("text", "Hello, this is a test reminder.")
        prefer_cloud = request.get("prefer_cloud", True)
        
        success = voice_alarm.play_alarm_and_speak(text, prefer_cloud)
        
        if success:
            return {"status": "success", "message": f"Successfully played alarm and spoke: {text}"}
        else:
            return {"status": "error", "message": "Failed to play alarm and speak"}
    except Exception as e:
        return {"status": "error", "message": f"Error in alarm and speak: {str(e)}"}


@router.get("/voice/status")
async def get_voice_system_status():
    """Get the status of the voice alarm system."""
    try:
        status = voice_alarm.get_system_status()
        return {"status": "success", "voice_system": status}
    except Exception as e:
        return {"status": "error", "message": f"Error getting voice system status: {str(e)}"}


