"""
Voice-based Distress Detection using Wav2Vec2 + Logistic Regression
-------------------------------------------------------------------
Extracts 768-dim features from audio using pretrained Wav2Vec2 model,
then classifies distress vs normal speech using a trained logistic regression model.
"""

import os
import numpy as np
import torch
import librosa
from transformers import Wav2Vec2Processor, Wav2Vec2Model
from sklearn.linear_model import LogisticRegression
import joblib
from pathlib import Path
from typing import Tuple, Optional, Dict
import logging

logger = logging.getLogger(__name__)

class VoiceDistressDetector:
    """Detects distress from voice audio using Wav2Vec2 features + Logistic Regression."""
    
    def __init__(self, model_path: Optional[str] = None):
        """
        Initialize the voice distress detector.
        
        Args:
            model_path: Path to trained logistic regression model (default: models/voice_distress_lr.pkl)
        """
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model_path = model_path or os.path.join("models", "voice_distress_lr.pkl")
        
        # Load Wav2Vec2 model and processor (pretrained)
        print("⏳ Loading Wav2Vec2 model for feature extraction...")
        try:
            self.processor = Wav2Vec2Processor.from_pretrained("facebook/wav2vec2-base")
            self.wav2vec2_model = Wav2Vec2Model.from_pretrained("facebook/wav2vec2-base")
            self.wav2vec2_model.to(self.device)
            self.wav2vec2_model.eval()  # Set to evaluation mode
            print("✅ Wav2Vec2 model loaded successfully!")
        except Exception as e:
            logger.error(f"Failed to load Wav2Vec2 model: {e}")
            raise
        
        # Load trained logistic regression model
        self.lr_model = None
        if os.path.exists(self.model_path):
            try:
                self.lr_model = joblib.load(self.model_path)
                print(f"✅ Loaded trained logistic regression model from {self.model_path}")
            except Exception as e:
                logger.warning(f"Failed to load LR model from {self.model_path}: {e}")
                print(f"⚠️ No trained model found. Please train the model first using train_voice_distress.py")
        else:
            print(f"⚠️ No trained model found at {self.model_path}")
            print(f"   Please train the model first using train_voice_distress.py")
    
    def extract_features(self, audio_data: bytes, sample_rate: int = 16000) -> np.ndarray:
        """
        Extract 768-dim feature embedding from audio using Wav2Vec2.
        
        Args:
            audio_data: Raw audio bytes
            sample_rate: Target sample rate (Wav2Vec2 expects 16kHz)
            
        Returns:
            768-dimensional feature vector (numpy array)
        """
        try:
            # Convert bytes to audio array using librosa
            import io
            audio_io = io.BytesIO(audio_data)
            
            # Load audio with librosa (converts to 16kHz automatically)
            y, sr = librosa.load(audio_io, sr=sample_rate)
            
            # Process with Wav2Vec2
            inputs = self.processor(y, sampling_rate=sr, return_tensors="pt")
            
            # Move inputs to device
            inputs = {k: v.to(self.device) for k, v in inputs.items()}
            
            # Extract features (no gradient needed)
            with torch.no_grad():
                outputs = self.wav2vec2_model(**inputs)
                # Use mean pooling over sequence length to get fixed-size embedding
                # outputs.last_hidden_state shape: (batch, seq_len, 768)
                features = outputs.last_hidden_state.mean(dim=1).squeeze().cpu().numpy()
            
            return features
            
        except Exception as e:
            logger.error(f"Error extracting features: {e}")
            # Return zero vector as fallback
            return np.zeros(768)
    
    def predict(self, audio_data: bytes, sample_rate: int = 16000) -> Dict[str, float]:
        """
        Predict distress from audio.
        
        Args:
            audio_data: Raw audio bytes
            sample_rate: Target sample rate (default: 16000)
            
        Returns:
            Dictionary with:
                - is_distress: bool (True if distress detected)
                - distress_probability: float (0-1, probability of distress)
                - normal_probability: float (0-1, probability of normal speech)
        """
        if self.lr_model is None:
            return {
                "is_distress": False,
                "distress_probability": 0.0,
                "normal_probability": 1.0,
                "error": "Model not trained. Please train the model first."
            }
        
        try:
            # Extract features
            features = self.extract_features(audio_data, sample_rate)
            
            # Reshape for sklearn (needs 2D array)
            features_2d = features.reshape(1, -1)
            
            # Predict probabilities
            probabilities = self.lr_model.predict_proba(features_2d)[0]
            
            # Get class labels (assuming binary: [normal, distress] or [distress, normal])
            classes = self.lr_model.classes_
            
            # Determine which class is which
            if len(classes) == 2:
                # Binary classification
                if classes[0] == 0 or classes[0] == "normal":
                    normal_prob = probabilities[0]
                    distress_prob = probabilities[1]
                else:
                    distress_prob = probabilities[0]
                    normal_prob = probabilities[1]
            else:
                # Multi-class (shouldn't happen, but handle it)
                distress_prob = probabilities[1] if len(probabilities) > 1 else 0.0
                normal_prob = probabilities[0]
            
            # Threshold at 0.5 for binary classification
            is_distress = distress_prob >= 0.5
            
            return {
                "is_distress": is_distress,
                "distress_probability": float(distress_prob),
                "normal_probability": float(normal_prob),
                "confidence": float(abs(distress_prob - normal_prob))  # How confident the model is
            }
            
        except Exception as e:
            logger.error(f"Error predicting distress: {e}")
            return {
                "is_distress": False,
                "distress_probability": 0.0,
                "normal_probability": 1.0,
                "error": str(e)
            }
    
    def get_distress_score(self, audio_data: bytes, sample_rate: int = 16000) -> float:
        """
        Get distress score (0-1) from audio.
        Convenience method that returns just the distress probability.
        
        Args:
            audio_data: Raw audio bytes
            sample_rate: Target sample rate (default: 16000)
            
        Returns:
            Distress score (0.0 = normal, 1.0 = high distress)
        """
        result = self.predict(audio_data, sample_rate)
        return result.get("distress_probability", 0.0)


# Global instance (lazy loading)
_voice_detector_instance = None

def get_voice_detector() -> VoiceDistressDetector:
    """Get or create global voice distress detector instance."""
    global _voice_detector_instance
    if _voice_detector_instance is None:
        _voice_detector_instance = VoiceDistressDetector()
    return _voice_detector_instance

