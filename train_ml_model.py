#!/usr/bin/env python3
"""
Training script for ML Distress Detection Model
Run this script to train the initial model with synthetic data.
"""

import asyncio
import sys
from pathlib import Path

# Add the app directory to Python path
sys.path.append(str(Path(__file__).parent / "app"))

from app.services.ml_distress_detector import MLDistressDetector
from app.services.ml_model_monitor import MLModelMonitor


async def main():
    print("🚀 Starting ML Distress Detection Training...")
    
    # Initialize the ML detector
    detector = MLDistressDetector()
    monitor = MLModelMonitor()
    
    print("📊 Training model with synthetic data...")
    
    # Train the model
    try:
        metrics = detector.train_model()
        
        print("✅ Model training completed!")
        print(f"📈 Best model: {metrics['model_name']}")
        print(f"🎯 Accuracy: {metrics['accuracy']:.3f}")
        print(f"📊 CV Score: {metrics['cv_score']:.3f}")
        
        # Generate initial performance report
        print("\n📋 Generating performance report...")
        report = monitor.generate_performance_report(7)
        
        print("📊 Performance Report:")
        print(f"  - Total predictions: {report['prediction_metrics']['total_predictions']}")
        print(f"  - Average confidence: {report['prediction_metrics']['avg_confidence']:.3f}")
        print(f"  - Training samples: {report['training_data_stats']['total_samples']}")
        
        # Get recommendations
        recommendations = monitor.get_model_recommendations()
        if recommendations:
            print("\n💡 Recommendations:")
            for rec in recommendations:
                print(f"  - {rec}")
        
        print("\n🎉 Training completed successfully!")
        print("🔗 You can now use the ML endpoints:")
        print("  - POST /api/agents/ml/distress - Get ML predictions")
        print("  - POST /api/agents/ml/train - Retrain model")
        print("  - GET /api/agents/ml/performance - View model metrics")
        print("  - GET /api/agents/ml/monitor/report - Full performance report")
        
    except Exception as e:
        print(f"❌ Training failed: {e}")
        return 1
    
    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
