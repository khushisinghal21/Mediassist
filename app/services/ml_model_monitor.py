import json
import sqlite3
from typing import Dict, List, Tuple
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path

from app.db import get_conn


class MLModelMonitor:
    """
    Monitor and evaluate ML model performance over time.
    Provides insights into model accuracy, drift detection, and performance metrics.
    """
    
    def __init__(self):
        self.monitoring_path = Path("monitoring")
        self.monitoring_path.mkdir(exist_ok=True)
    
    def get_prediction_accuracy(self, days: int = 7) -> Dict:
        """
        Calculate prediction accuracy over the last N days.
        """
        with get_conn() as conn:
            cursor = conn.cursor()
            
            # Get predictions from last N days
            cutoff_date = datetime.now() - timedelta(days=days)
            cursor.execute("""
                SELECT predicted_level, predicted_score, confidence, created_at
                FROM distress_predictions 
                WHERE created_at >= ?
                ORDER BY created_at DESC
            """, (cutoff_date,))
            
            predictions = cursor.fetchall()
        
        if not predictions:
            return {
                "total_predictions": 0,
                "avg_confidence": 0,
                "high_confidence_count": 0,
                "low_confidence_count": 0,
                "level_distribution": {},
                "score_statistics": {"mean": 0, "std": 0, "min": 0, "max": 0, "median": 0},
                "period_days": days
            }
        
        # Analyze prediction patterns
        df = pd.DataFrame(predictions, columns=['level', 'score', 'confidence', 'created_at'])
        
        # Calculate metrics
        avg_confidence = df['confidence'].mean()
        high_confidence_predictions = len(df[df['confidence'] > 0.8])
        low_confidence_predictions = len(df[df['confidence'] < 0.5])
        
        # Distribution of distress levels
        level_distribution = df['level'].value_counts().to_dict()
        
        # Score distribution
        score_stats = {
            'mean': df['score'].mean(),
            'std': df['score'].std(),
            'min': df['score'].min(),
            'max': df['score'].max(),
            'median': df['score'].median()
        }
        
        return {
            'total_predictions': len(predictions),
            'avg_confidence': avg_confidence,
            'high_confidence_count': high_confidence_predictions,
            'low_confidence_count': low_confidence_predictions,
            'level_distribution': level_distribution,
            'score_statistics': score_stats,
            'period_days': days
        }
    
    def detect_model_drift(self, baseline_days: int = 30, current_days: int = 7) -> Dict:
        """
        Detect if the model performance has drifted from baseline.
        """
        baseline_metrics = self.get_prediction_accuracy(baseline_days)
        current_metrics = self.get_prediction_accuracy(current_days)
        
        def insufficient_data(reason: str) -> Dict:
            return {
                'error': reason,
                'significant_drift': False,
                'confidence_drift': 0,
                'mean_score_drift': 0,
                'std_score_drift': 0,
                'level_distribution_drift': 0,
                'baseline_period': f"{baseline_days} days",
                'current_period': f"{current_days} days",
                'drift_threshold': 0.1
            }
        
        if 'error' in baseline_metrics or 'error' in current_metrics:
            return insufficient_data("Insufficient data for drift detection")
        
        baseline_total = baseline_metrics.get('total_predictions', 0)
        current_total = current_metrics.get('total_predictions', 0)
        if baseline_total == 0 or current_total == 0:
            return insufficient_data("No predictions available for drift detection")
        
        # Compare key metrics
        confidence_drift = abs(baseline_metrics['avg_confidence'] - current_metrics['avg_confidence'])
        
        # Score distribution drift
        baseline_scores = baseline_metrics['score_statistics']
        current_scores = current_metrics['score_statistics']
        
        mean_drift = abs(baseline_scores['mean'] - current_scores['mean'])
        std_drift = abs(baseline_scores['std'] - current_scores['std'])
        
        # Level distribution drift
        baseline_levels = baseline_metrics['level_distribution']
        current_levels = current_metrics['level_distribution']
        
        level_drift = 0
        for level in set(list(baseline_levels.keys()) + list(current_levels.keys())):
            baseline_pct = baseline_levels.get(level, 0) / baseline_total
            current_pct = current_levels.get(level, 0) / current_total
            level_drift += abs(baseline_pct - current_pct)
        
        # Determine if drift is significant
        drift_threshold = 0.1  # 10% change threshold
        significant_drift = (
            confidence_drift > drift_threshold or
            mean_drift > drift_threshold or
            level_drift > drift_threshold
        )
        
        return {
            'significant_drift': significant_drift,
            'confidence_drift': confidence_drift,
            'mean_score_drift': mean_drift,
            'std_score_drift': std_drift,
            'level_distribution_drift': level_drift,
            'baseline_period': f"{baseline_days} days",
            'current_period': f"{current_days} days",
            'drift_threshold': drift_threshold
        }
    
    def generate_performance_report(self, days: int = 30) -> Dict:
        """
        Generate comprehensive performance report.
        """
        # Get basic metrics
        accuracy_metrics = self.get_prediction_accuracy(days)
        
        # Get drift detection
        drift_metrics = self.detect_model_drift()
        
        # Get model performance from database
        with get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT accuracy, precision, recall, f1_score, created_at, model_name
                FROM ml_models 
                WHERE is_active = TRUE
                ORDER BY created_at DESC
                LIMIT 1
            """)
            model_perf = cursor.fetchone()
        
        # Get training data statistics
        with get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT COUNT(*) as total_samples,
                       COUNT(DISTINCT distress_level) as unique_levels,
                       AVG(distress_score) as avg_score,
                       MIN(timestamp) as first_sample,
                       MAX(timestamp) as last_sample
                FROM distress_training_data
            """)
            training_stats = cursor.fetchone()
        
        # Calculate prediction volume over time
        with get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT DATE(created_at) as date, COUNT(*) as count
                FROM distress_predictions 
                WHERE created_at >= date('now', '-{} days')
                GROUP BY DATE(created_at)
                ORDER BY date DESC
            """.format(days))
            
            daily_predictions = cursor.fetchall()
        
        return {
            'report_generated': datetime.now().isoformat(),
            'period_days': days,
            'prediction_metrics': accuracy_metrics,
            'drift_detection': drift_metrics,
            'model_performance': {
                'accuracy': model_perf[0] if model_perf else None,
                'precision': model_perf[1] if model_perf else None,
                'recall': model_perf[2] if model_perf else None,
                'f1_score': model_perf[3] if model_perf else None,
                'last_trained': model_perf[4] if model_perf else None,
                'model_name': model_perf[5] if model_perf else None
            },
            'training_data_stats': {
                'total_samples': training_stats[0] if training_stats else 0,
                'unique_levels': training_stats[1] if training_stats else 0,
                'avg_score': training_stats[2] if training_stats else 0,
                'first_sample': training_stats[3] if training_stats else None,
                'last_sample': training_stats[4] if training_stats else None
            },
            'daily_prediction_volume': [
                {'date': row[0], 'count': row[1]} for row in daily_predictions
            ]
        }
    
    def create_performance_visualization(self, days: int = 30) -> str:
        """
        Create performance visualization charts.
        """
        try:
            # Get prediction data
            with get_conn() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT predicted_score, confidence, predicted_level, created_at
                    FROM distress_predictions 
                    WHERE created_at >= date('now', '-{} days')
                    ORDER BY created_at
                """.format(days))
                
                data = cursor.fetchall()
            
            if not data:
                return "No data available for visualization"
            
            df = pd.DataFrame(data, columns=['score', 'confidence', 'level', 'created_at'])
            df['created_at'] = pd.to_datetime(df['created_at'])
            
            # Create subplots
            fig, axes = plt.subplots(2, 2, figsize=(15, 10))
            fig.suptitle(f'ML Distress Detection Performance ({days} days)', fontsize=16)
            
            # 1. Score distribution over time
            axes[0, 0].plot(df['created_at'], df['score'], alpha=0.6)
            axes[0, 0].set_title('Distress Score Over Time')
            axes[0, 0].set_ylabel('Distress Score')
            axes[0, 0].tick_params(axis='x', rotation=45)
            
            # 2. Confidence distribution
            axes[0, 1].hist(df['confidence'], bins=20, alpha=0.7, color='skyblue')
            axes[0, 1].set_title('Model Confidence Distribution')
            axes[0, 1].set_xlabel('Confidence Score')
            axes[0, 1].set_ylabel('Frequency')
            
            # 3. Level distribution
            level_counts = df['level'].value_counts()
            axes[1, 0].pie(level_counts.values, labels=level_counts.index, autopct='%1.1f%%')
            axes[1, 0].set_title('Distress Level Distribution')
            
            # 4. Confidence vs Score scatter
            axes[1, 1].scatter(df['score'], df['confidence'], alpha=0.6)
            axes[1, 1].set_title('Confidence vs Distress Score')
            axes[1, 1].set_xlabel('Distress Score')
            axes[1, 1].set_ylabel('Confidence')
            
            plt.tight_layout()
            
            # Save plot
            plot_path = self.monitoring_path / f"performance_{days}d_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            plt.savefig(plot_path, dpi=300, bbox_inches='tight')
            plt.close()
            
            return str(plot_path)
            
        except Exception as e:
            return f"Error creating visualization: {str(e)}"
    
    def get_model_recommendations(self) -> List[str]:
        """
        Generate recommendations for model improvement.
        """
        recommendations = []
        
        # Check training data size
        with get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM distress_training_data")
            training_count = cursor.fetchone()[0]
        
        if training_count < 100:
            recommendations.append("Increase training data size - currently only {} samples".format(training_count))
        
        # Check data balance
        with get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT distress_level, COUNT(*) 
                FROM distress_training_data 
                GROUP BY distress_level
            """)
            level_counts = dict(cursor.fetchall())
        
        if level_counts:
            max_count = max(level_counts.values())
            min_count = min(level_counts.values())
            if max_count > min_count * 3:
                recommendations.append("Address class imbalance in training data")
        
        # Check recent performance
        recent_metrics = self.get_prediction_accuracy(7)
        if 'avg_confidence' in recent_metrics and recent_metrics['avg_confidence'] < 0.7:
            recommendations.append("Model confidence is low - consider retraining")
        
        # Check for drift
        drift_metrics = self.detect_model_drift()
        if drift_metrics.get('significant_drift', False):
            recommendations.append("Model drift detected - retrain with recent data")
        
        # Check prediction volume
        with get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT COUNT(*) 
                FROM distress_predictions 
                WHERE created_at >= date('now', '-7 days')
            """)
            recent_predictions = cursor.fetchone()[0]
        
        if recent_predictions < 10:
            recommendations.append("Low prediction volume - consider increasing usage")
        
        return recommendations
