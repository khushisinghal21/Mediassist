import asyncio
import json
import sqlite3
from typing import Dict, List, Tuple, Optional
from pathlib import Path
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from collections import deque
import threading
import time

from app.db import get_conn


class RealTimeDataCollector:
    """
    Real-time data collection and continuous learning system for ML distress detection.
    Collects user interactions, processes feedback, and enables continuous model improvement.
    """
    
    def __init__(self, max_buffer_size: int = 1000):
        self.max_buffer_size = max_buffer_size
        self.interaction_buffer = deque(maxlen=max_buffer_size)
        self.feedback_buffer = deque(maxlen=max_buffer_size)
        self.is_collecting = False
        self.collection_thread = None
        
        # Real-time metrics
        self.metrics = {
            'total_interactions': 0,
            'high_distress_count': 0,
            'critical_distress_count': 0,
            'avg_confidence': 0.0,
            'last_update': datetime.now()
        }
    
    def start_collection(self):
        """Start real-time data collection."""
        if not self.is_collecting:
            self.is_collecting = True
            self.collection_thread = threading.Thread(target=self._collection_loop, daemon=True)
            self.collection_thread.start()
            print("🔄 Real-time data collection started")
    
    def stop_collection(self):
        """Stop real-time data collection."""
        self.is_collecting = False
        if self.collection_thread:
            self.collection_thread.join()
        print("⏹️ Real-time data collection stopped")
    
    def _collection_loop(self):
        """Main collection loop running in background."""
        while self.is_collecting:
            try:
                # Process buffered interactions
                self._process_interaction_buffer()
                
                # Process feedback buffer
                self._process_feedback_buffer()
                
                # Update real-time metrics
                self._update_metrics()
                
                # Sleep for a short interval
                time.sleep(5)  # Process every 5 seconds
                
            except Exception as e:
                print(f"Error in collection loop: {e}")
                time.sleep(10)  # Wait longer on error
    
    def log_interaction(self, user_id: str, text: str, distress_score: float, 
                       distress_level: str, confidence: float, agent_used: str,
                       emotion_label: Optional[str] = None, emotion_score: Optional[float] = None):
        """Log a real-time user interaction."""
        interaction = {
            'timestamp': datetime.now(),
            'user_id': user_id,
            'text': text,
            'distress_score': distress_score,
            'distress_level': distress_level,
            'confidence': confidence,
            'agent_used': agent_used,
            'emotion_label': emotion_label,
            'emotion_score': emotion_score,
            'processed': False
        }
        
        self.interaction_buffer.append(interaction)
        self.metrics['total_interactions'] += 1
        
        # Update distress counts
        if distress_level == 'High':
            self.metrics['high_distress_count'] += 1
        elif distress_level == 'Critical':
            self.metrics['critical_distress_count'] += 1
    
    def log_feedback(self, user_id: str, text: str, predicted_level: str, 
                    actual_level: str, feedback_score: float, comments: str = ""):
        """Log user feedback on ML predictions."""
        feedback = {
            'timestamp': datetime.now(),
            'user_id': user_id,
            'text': text,
            'predicted_level': predicted_level,
            'actual_level': actual_level,
            'feedback_score': feedback_score,  # 1.0 = correct, 0.0 = incorrect
            'comments': comments,
            'processed': False
        }
        
        self.feedback_buffer.append(feedback)
    
    def _process_interaction_buffer(self):
        """Process buffered interactions and store in database."""
        if not self.interaction_buffer:
            return
        
        interactions_to_process = []
        for interaction in list(self.interaction_buffer):
            if not interaction['processed']:
                interactions_to_process.append(interaction)
                interaction['processed'] = True
        
        if interactions_to_process:
            self._store_interactions(interactions_to_process)
    
    def _process_feedback_buffer(self):
        """Process buffered feedback and update model training data."""
        if not self.feedback_buffer:
            return
        
        feedback_to_process = []
        for feedback in list(self.feedback_buffer):
            if not feedback['processed']:
                feedback_to_process.append(feedback)
                feedback['processed'] = True
        
        if feedback_to_process:
            self._store_feedback(feedback_to_process)
    
    def _store_interactions(self, interactions: List[Dict]):
        """Store interactions in database for analysis."""
        if not interactions:
            return
        
        max_retries = 3
        for attempt in range(max_retries):
            try:
                with get_conn() as conn:
                    conn.execute("BEGIN IMMEDIATE")  # Immediate transaction mode to reduce locks
                    cursor = conn.cursor()
                    
                    for interaction in interactions:
                        try:
                            # Store in real-time interactions table
                            cursor.execute("""
                                INSERT INTO real_time_interactions 
                                (user_id, text, distress_score, distress_level, confidence, 
                                 agent_used, emotion_label, emotion_score, timestamp, processed)
                                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """, (
                                interaction['user_id'],
                                interaction['text'],
                                interaction['distress_score'],
                                interaction['distress_level'],
                                interaction['confidence'],
                                interaction['agent_used'],
                                interaction.get('emotion_label'),
                                interaction.get('emotion_score'),
                                interaction['timestamp'],
                                True
                            ))
                            
                            # Also store in training data if confidence is high
                            if interaction['confidence'] > 0.8:
                                try:
                                    self._add_to_training_data(interaction, conn)
                                except Exception:
                                    pass  # Skip if training data insert fails
                        
                        except sqlite3.OperationalError as e:
                            if 'locked' in str(e).lower():
                                raise  # Let outer retry loop handle it
                            raise
                
                # Success - exit retry loop (context manager handles commit/close)
                break
                
            except sqlite3.OperationalError as e:
                if 'locked' in str(e).lower():
                    if attempt < max_retries - 1:
                        time.sleep(0.2 * (attempt + 1))  # Exponential backoff
                        continue
                    else:
                        # If still locked after retries, skip this batch
                        print(f"[DataCollector] Database locked, skipping {len(interactions)} interactions")
                        return
                else:
                    print(f"[DataCollector] Database error: {e}")
                    return
            except Exception as e:
                print(f"[DataCollector] Error storing interactions: {e}")
                return
    
    def _store_feedback(self, feedback_list: List[Dict]):
        """Store user feedback in database."""
        if not feedback_list:
            return
        
        max_retries = 3
        for attempt in range(max_retries):
            try:
                with get_conn() as conn:
                    conn.execute("BEGIN IMMEDIATE")
                    cursor = conn.cursor()
                    
                    for feedback in feedback_list:
                        cursor.execute("""
                            INSERT INTO user_feedback 
                            (user_id, text, predicted_level, actual_level, feedback_score, 
                             comments, timestamp, processed)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """, (
                            feedback['user_id'],
                            feedback['text'],
                            feedback['predicted_level'],
                            feedback['actual_level'],
                            feedback['feedback_score'],
                            feedback['comments'],
                            feedback['timestamp'],
                            True
                        ))
                
                # Success - exit retry loop (context manager handles commit/close)
                break
                
            except sqlite3.OperationalError as e:
                if 'locked' in str(e).lower():
                    if attempt < max_retries - 1:
                        time.sleep(0.2 * (attempt + 1))
                        continue
                    else:
                        print(f"[DataCollector] Database locked, skipping {len(feedback_list)} feedback entries")
                        return
                else:
                    print(f"[DataCollector] Database error storing feedback: {e}")
                    return
            except Exception as e:
                print(f"[DataCollector] Error storing feedback: {e}")
                return
    
    def _add_to_training_data(self, interaction: Dict, conn=None):
        """Add high-confidence interactions to training data."""
        should_close = False
        if conn is None:
            conn = get_conn()
            should_close = True
        
        try:
            cursor = conn.cursor()
            
            # Check if this interaction already exists
            cursor.execute("""
                SELECT COUNT(*) FROM distress_training_data 
                WHERE text = ? AND user_id = ?
            """, (interaction['text'], interaction['user_id']))
            
            if cursor.fetchone()[0] == 0:
                # Add to training data
                cursor.execute("""
                    INSERT INTO distress_training_data 
                    (text, distress_level, distress_score, features_json, user_id, source)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    interaction['text'],
                    interaction['distress_level'],
                    interaction['distress_score'],
                    json.dumps({}),  # Features will be extracted during training
                    interaction['user_id'],
                    'real_time'
                ))
        finally:
            if should_close:
                conn.close()
    
    def _update_metrics(self):
        """Update real-time metrics."""
        if self.interaction_buffer:
            recent_interactions = list(self.interaction_buffer)[-100:]  # Last 100 interactions
            confidences = [i['confidence'] for i in recent_interactions]
            self.metrics['avg_confidence'] = np.mean(confidences) if confidences else 0.0
        
        self.metrics['last_update'] = datetime.now()
    
    def get_real_time_metrics(self) -> Dict:
        """Get current real-time metrics."""
        return {
            **self.metrics,
            'buffer_size': len(self.interaction_buffer),
            'feedback_buffer_size': len(self.feedback_buffer),
            'is_collecting': self.is_collecting
        }
    
    def get_recent_interactions(self, limit: int = 50) -> List[Dict]:
        """Get recent interactions for analysis."""
        return list(self.interaction_buffer)[-limit:]
    
    def get_feedback_summary(self, days: int = 7) -> Dict:
        """Get feedback summary for the last N days."""
        cutoff_date = datetime.now() - timedelta(days=days)
        
        with get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT 
                    COUNT(*) as total_feedback,
                    AVG(feedback_score) as avg_accuracy,
                    COUNT(CASE WHEN feedback_score >= 0.8 THEN 1 END) as correct_predictions,
                    COUNT(CASE WHEN feedback_score < 0.5 THEN 1 END) as incorrect_predictions
                FROM user_feedback 
                WHERE timestamp >= ?
            """, (cutoff_date,))
            
            result = cursor.fetchone()
            
            if result and result[0] > 0:
                return {
                    'total_feedback': result[0],
                    'avg_accuracy': result[1],
                    'correct_predictions': result[2],
                    'incorrect_predictions': result[3],
                    'accuracy_percentage': (result[2] / result[0]) * 100 if result[0] > 0 else 0
                }
            else:
                return {
                    'total_feedback': 0,
                    'avg_accuracy': 0,
                    'correct_predictions': 0,
                    'incorrect_predictions': 0,
                    'accuracy_percentage': 0
                }
    
    def trigger_model_update(self) -> bool:
        """Trigger model update if enough new data is available."""
        with get_conn() as conn:
            cursor = conn.cursor()
            
            # Check for new training data
            cursor.execute("""
                SELECT COUNT(*) FROM distress_training_data 
                WHERE source = 'real_time' AND timestamp >= date('now', '-1 day')
            """)
            
            new_samples = cursor.fetchone()[0]
            
            # Check for user feedback
            cursor.execute("""
                SELECT COUNT(*) FROM user_feedback 
                WHERE timestamp >= date('now', '-1 day')
            """)
            
            new_feedback = cursor.fetchone()[0]
            
            # Trigger update if we have significant new data
            return new_samples >= 10 or new_feedback >= 5
    
    def export_training_data(self, days: int = 30) -> pd.DataFrame:
        """Export recent training data for model retraining."""
        cutoff_date = datetime.now() - timedelta(days=days)
        
        with get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT text, distress_level, distress_score, user_id, timestamp, source
                FROM distress_training_data 
                WHERE timestamp >= ?
                ORDER BY timestamp DESC
            """, (cutoff_date,))
            
            data = cursor.fetchall()
        
        if data:
            df = pd.DataFrame(data, columns=[
                'text', 'distress_level', 'distress_score', 'user_id', 'timestamp', 'source'
            ])
            return df
        else:
            return pd.DataFrame()


class ContinuousLearningManager:
    """
    Manages continuous learning from real-time data.
    """
    
    def __init__(self, ml_detector, data_collector):
        self.ml_detector = ml_detector
        self.data_collector = data_collector
        self.last_retrain = datetime.now()
        self.retrain_interval = timedelta(hours=24)  # Retrain every 24 hours
        self.min_samples_for_retrain = 50
    
    def should_retrain(self) -> bool:
        """Check if model should be retrained."""
        # Check time interval
        if datetime.now() - self.last_retrain < self.retrain_interval:
            return False
        
        # Check if data collector suggests update
        if self.data_collector.trigger_model_update():
            return True
        
        # Check training data size
        training_df = self.data_collector.export_training_data(7)  # Last 7 days
        return len(training_df) >= self.min_samples_for_retrain
    
    async def retrain_if_needed(self) -> Dict:
        """Retrain model if conditions are met."""
        if not self.should_retrain():
            return {"status": "no_retrain_needed", "reason": "Conditions not met"}
        
        try:
            print("🔄 Starting continuous learning retrain...")
            
            # Retrain the model
            metrics = self.ml_detector.train_model()
            
            # Update last retrain time
            self.last_retrain = datetime.now()
            
            # Log retrain event
            with get_conn() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO model_retrain_log 
                    (retrain_time, accuracy, training_samples, trigger_reason)
                    VALUES (?, ?, ?, ?)
                """, (
                    self.last_retrain,
                    metrics.get('accuracy', 0),
                    len(self.data_collector.export_training_data(7)),
                    'continuous_learning'
                ))
            
            return {
                "status": "success",
                "metrics": metrics,
                "retrain_time": self.last_retrain.isoformat()
            }
            
        except Exception as e:
            return {
                "status": "error",
                "error": str(e),
                "retrain_time": self.last_retrain.isoformat()
            }
    
    def get_learning_status(self) -> Dict:
        """Get current learning status."""
        training_df = self.data_collector.export_training_data(7)
        
        return {
            "last_retrain": self.last_retrain.isoformat(),
            "next_retrain_due": (self.last_retrain + self.retrain_interval).isoformat(),
            "recent_training_samples": len(training_df),
            "min_samples_for_retrain": self.min_samples_for_retrain,
            "should_retrain": self.should_retrain(),
            "retrain_interval_hours": self.retrain_interval.total_seconds() / 3600
        }
