import json
import sqlite3
from typing import Dict, List, Tuple, Optional
from pathlib import Path
from collections import Counter
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.decomposition import TruncatedSVD
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score
from sklearn.preprocessing import StandardScaler
import joblib
import re
from datetime import datetime

from app.db import get_conn


class MLDistressDetector:
    """
    Machine Learning-based distress detection system for elderly care.
    Replaces rule-based approach with trained ML models.
    """
    
    def __init__(self):
        self.model = None
        self.vectorizer = None
        self.scaler = StandardScaler()
        self.feature_names = []
        self.model_version = "1.0"
        self.model_path = Path("models/distress_detector.pkl")
        self.scaler_path = Path("models/distress_scaler.pkl")
        self.vectorizer_path = Path("models/distress_vectorizer.pkl")
        self.text_reducer = None
        self.text_reducer_path = Path("models/distress_text_svd.pkl")
        self._vectorizer_params = {
            "max_features": 300,
            "ngram_range": (1, 2),
            "min_df": 1,
            "stop_words": "english"
        }
        self._text_embedding_components = 50
        self._level_hierarchy = ['Normal', 'Low', 'Moderate', 'High', 'Critical']
        
        # Sentiment-based distress thresholds
        # Format: {sentiment_label: (confidence_threshold, distress_score, distress_level)}
        # MUCH SAFER AND REALISTIC THRESHOLDS
        self.sentiment_thresholds = {
    # Only trigger HIGH distress when confidence is VERY high
    'fear': (0.65, 0.85, 'High'),
    'panic': (0.65, 0.85, 'High'),
    'anger': (0.70, 0.75, 'High'),
    'sad': (0.75, 0.65, 'Moderate'),
    'sadness': (0.75, 0.65, 'Moderate'),
    'anxious': (0.75, 0.60, 'Moderate'),
    'anxiety': (0.75, 0.60, 'Moderate'),
    'depressed': (0.70, 0.75, 'High'),
    'depression': (0.70, 0.75, 'High'),

    # “worried”, “stressed” are NOT distress unless confidence is extremely high
    'worried': (0.85, 0.40, 'Low'),
    'stressed': (0.85, 0.40, 'Low'),
}
        
        # Create models directory
        self.model_path.parent.mkdir(exist_ok=True)
        
        # Load existing model if available
        self._load_model()
    
    def extract_features(self, text: str) -> Dict:
        """
        Extract comprehensive features from text for ML model.
        Combines linguistic, semantic, and contextual features.
        """
        features = {}
        
        # Basic text statistics
        features['word_count'] = len(text.split())
        features['char_count'] = len(text)
        features['sentence_count'] = len(re.split(r'[.!?]+', text))
        features['avg_word_length'] = np.mean([len(word) for word in text.split()]) if text.split() else 0
        
        # Punctuation analysis
        features['exclamation_count'] = text.count('!')
        features['question_count'] = text.count('?')
        features['period_count'] = text.count('.')
        features['comma_count'] = text.count(',')
        features['exclamation_ratio'] = features['exclamation_count'] / max(features['word_count'], 1)
        
        # Capitalization analysis
        features['caps_count'] = sum(1 for c in text if c.isupper())
        features['caps_ratio'] = features['caps_count'] / max(features['char_count'], 1)
        features['all_caps_words'] = sum(1 for word in text.split() if word.isupper() and len(word) > 2)
        
        # Emotional indicators (context-sensitive)
        text_lower = text.lower()
        emotional_words_high = [
            'pain', 'hurt', 'severe', 'critical', 'emergency', 'help me', 'can\'t breathe',
            'chest pain', 'unconscious', 'bleeding', 'fell', 'can\'t move', 'dying'
        ]
        emotional_words_medium = [
            'worried', 'scared', 'help', 'fall', 'dizzy', 'depressed', 'sad', 'hopeless',
            'helpless', 'crying', 'upset', 'angry', 'frustrated', 'anxious', 'nervous',
            'stressed', 'overwhelmed', 'exhausted', 'weak', 'sick'
        ]
        emotional_words_low = [
            'tired', 'sleepy', 'fatigued'  # Lower severity emotional words
        ]
        
        # Check for positive context indicators that reduce distress
        positive_context = [
            'fine', 'okay', 'ok', 'good', 'well', 'alright', 'otherwise fine', 'doing well',
            'feeling better', 'improving', 'manageable', 'under control', 'happy', 'excited'
        ]
        has_positive_context = any(phrase in text_lower for phrase in positive_context)
        features['has_positive_context'] = 1 if has_positive_context else 0
        
        # Count emotional words with different weights
        high_distress_count = sum(1 for word in emotional_words_high if word in text_lower)
        medium_distress_count = sum(1 for word in emotional_words_medium if word in text_lower)
        low_distress_count = sum(1 for word in emotional_words_low if word in text_lower)
        
        # Weighted emotional word count (high words count more)
        features['emotional_word_count'] = (high_distress_count * 3 + 
                                          medium_distress_count * 2 + 
                                          low_distress_count * 1)
        
        # Reduce emotional word count if positive context exists
        if has_positive_context:
            features['emotional_word_count'] = max(0, features['emotional_word_count'] - 2)
            # Further reduce low-severity words in positive context
            if low_distress_count > 0:
                features['emotional_word_count'] = max(0, features['emotional_word_count'] - low_distress_count)
        
        features['emotional_word_ratio'] = features['emotional_word_count'] / max(features['word_count'], 1)
        
        # Urgency indicators
        urgency_words = [
            'urgent', 'emergency', 'immediate', 'critical', 'severe', 'serious', 'help', 'now',
            'asap', 'quickly', 'fast', 'immediately'
        ]
        features['urgency_word_count'] = sum(1 for word in urgency_words if word in text.lower())
        features['urgency_word_ratio'] = features['urgency_word_count'] / max(features['word_count'], 1)
        
        # Medical indicators
        medical_words = [
            'pain', 'hurt', 'injury', 'medicine', 'medication', 'doctor', 'hospital', 'symptoms',
            'breathing', 'chest', 'heart', 'blood', 'pressure', 'temperature', 'fever'
        ]
        features['medical_word_count'] = sum(1 for word in medical_words if word in text.lower())
        features['medical_word_ratio'] = features['medical_word_count'] / max(features['word_count'], 1)
        
        # Repetition analysis
        words = text.lower().split()
        if len(words) > 3:
            word_counts = {}
            for word in words:
                if len(word) > 2:
                    word_counts[word] = word_counts.get(word, 0) + 1
            max_repetition = max(word_counts.values()) if word_counts else 1
            features['max_word_repetition'] = max_repetition
            features['repetition_ratio'] = max_repetition / max(len(words), 1)
        else:
            features['max_word_repetition'] = 1
            features['repetition_ratio'] = 0
        
        # Text complexity
        features['unique_word_ratio'] = len(set(words)) / max(len(words), 1)
        
        # Time-based features (if timestamp available)
        features['hour_of_day'] = datetime.now().hour
        features['is_weekend'] = datetime.now().weekday() >= 5
        
        return features
    
    def prepare_training_data(self) -> Tuple[np.ndarray, np.ndarray, List[str]]:
        """
        Prepare training data from database and external sources.
        """
        # Load data from database
        with get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT text, distress_level, distress_score, features_json 
                FROM distress_training_data 
                WHERE source IN ('manual', 'rule_based')
            """)
            db_data = cursor.fetchall()
        
        # Convert to DataFrame
        if db_data:
            df = pd.DataFrame(db_data, columns=['text', 'distress_level', 'distress_score', 'features_json'])
        else:
            # Create synthetic training data if no real data exists
            df = self._create_synthetic_training_data()
        
        # Extract features
        feature_list = []
        labels = []
        
        for _, row in df.iterrows():
            if 'features_json' in row and row['features_json']:
                features = json.loads(row['features_json'])
            else:
                features = self.extract_features(row['text'])
            
            feature_list.append(features)
            labels.append(row['distress_score'])
        
        # Convert to feature matrix
        feature_df = pd.DataFrame(feature_list)
        self.feature_names = feature_df.columns.tolist()
        
        X = feature_df.values
        y = np.array(labels)
        texts = df['text'].tolist()
        
        return X, y, texts
    
    def _create_synthetic_training_data(self) -> pd.DataFrame:
        """
        Create synthetic training data for initial model training.
        """
        synthetic_data = [
            # Critical distress examples
            ("EMERGENCY! I can't breathe! Help me!", "Critical", 0.95),
            ("I'm having severe chest pain! Call 911!", "Critical", 0.90),
            ("I fell and can't move! Help!", "Critical", 0.85),
            ("I'm unconscious and need immediate help!", "Critical", 0.88),
            ("My heart is pounding and I think I'm having a stroke", "Critical", 0.93),
            ("I can't feel my arm and my chest is tight", "Critical", 0.91),
            
            # High distress examples
            ("I'm in terrible pain and scared", "High", 0.75),
            ("I feel dizzy and can't stand up", "High", 0.70),
            ("I'm having a panic attack!", "High", 0.72),
            ("I'm bleeding and need help", "High", 0.68),
            ("My blood pressure is very high and I feel faint", "High", 0.73),
            ("I'm shaking and can't calm down", "High", 0.69),
            
            # Moderate distress examples
            ("I'm worried about my health", "Moderate", 0.55),
            ("I feel sick and tired", "Moderate", 0.50),
            ("I'm anxious about my medication", "Moderate", 0.45),
            ("I have a headache and feel weak", "Moderate", 0.48),
            ("I'm feeling short of breath but it's manageable", "Moderate", 0.52),
            ("My joints hurt and I'm getting nervous", "Moderate", 0.46),
            
            # Low distress examples
            ("I'm feeling a bit down today", "Low", 0.30),
            ("I'm concerned about my symptoms", "Low", 0.25),
            ("I feel tired and not myself", "Low", 0.28),
            ("I'm worried about my appointment", "Low", 0.22),
            ("I've been slightly lightheaded this week", "Low", 0.27),
            ("I keep losing focus and it's bothering me", "Low", 0.24),
            
            # Normal examples
            ("Hello, how are you?", "Normal", 0.05),
            ("I'm doing well today", "Normal", 0.02),
            ("Can you remind me about my medication?", "Normal", 0.08),
            ("What's the weather like?", "Normal", 0.01),
            ("I read a book and feel relaxed", "Normal", 0.03),
            ("Let's talk about gardening tips", "Normal", 0.02),
        ]
        
        df = pd.DataFrame(synthetic_data, columns=['text', 'distress_level', 'distress_score'])
        return df
    
    def _create_vectorizer(self) -> TfidfVectorizer:
        """Return a configured TF-IDF vectorizer."""
        return TfidfVectorizer(**self._vectorizer_params)
    
    def _fit_text_reducer(self, matrix) -> Tuple[TruncatedSVD, np.ndarray]:
        """Fit dimensionality reduction for sparse text features."""
        if matrix.shape[1] <= 1 or matrix.shape[0] <= 1:
            reducer = TruncatedSVD(n_components=1, random_state=42)
            return reducer, reducer.fit_transform(matrix)
        
        n_components = min(
            self._text_embedding_components,
            matrix.shape[1] - 1,
            matrix.shape[0] - 1
        )
        n_components = max(1, n_components)
        reducer = TruncatedSVD(n_components=n_components, random_state=42)
        return reducer, reducer.fit_transform(matrix)
    
    def _promote_level(self, current: str, proposed: str) -> str:
        """Return the higher-severity level between current and proposed."""
        try:
            current_idx = self._level_hierarchy.index(current)
            proposed_idx = self._level_hierarchy.index(proposed)
            return proposed if proposed_idx > current_idx else current
        except ValueError:
            return proposed
    
    def train_model(self, test_size: float = 0.2) -> Dict:
        """
        Train the ML model for distress detection.
        """
        print("Preparing training data...")
        X_numeric, y, texts = self.prepare_training_data()
        
        print(f"Training data shape: {X_numeric.shape}")
        print(f"Label distribution: {np.histogram(y, bins=5)[0]}")
        
        y_categories = np.array(self._score_to_category(y))
        stratify_labels = y_categories if len(set(y_categories)) > 1 else None
        
        (
            X_train_numeric,
            X_test_numeric,
            y_train_cat,
            y_test_cat,
            texts_train,
            texts_test
        ) = train_test_split(
            X_numeric,
            y_categories,
            texts,
            test_size=test_size,
            random_state=42,
            stratify=stratify_labels
        )
        
        # Fit scalers/vectorizers on training split only
        X_train_scaled = self.scaler.fit_transform(X_train_numeric)
        X_test_scaled = self.scaler.transform(X_test_numeric)
        
        self.vectorizer = self._create_vectorizer()
        X_train_text = self.vectorizer.fit_transform(texts_train)
        X_test_text = self.vectorizer.transform(texts_test)
        
        self.text_reducer, X_train_text_reduced = self._fit_text_reducer(X_train_text)
        X_test_text_reduced = self.text_reducer.transform(X_test_text)
        
        X_train = np.hstack([X_train_scaled, X_train_text_reduced])
        X_test = np.hstack([X_test_scaled, X_test_text_reduced])
        
        models = {
            'LogisticRegression+TFIDF': LogisticRegression(
                random_state=42,
                max_iter=2000,
                class_weight='balanced',
                multi_class='auto'
            ),
            'RandomForest': RandomForestClassifier(n_estimators=200, random_state=42, class_weight='balanced'),
            'GradientBoosting': GradientBoostingClassifier(random_state=42)
        }
        
        best_model = None
        best_name = ""
        best_score = -1
        best_cv_score = None
        best_predictions = None
        best_val_accuracy = -1
        
        class_counts = Counter(y_train_cat)
        min_class = min(class_counts.values()) if class_counts else 0
        cv_folds = min(3, min_class) if min_class >= 2 else 0
        
        for name, model in models.items():
            print(f"Training {name}...")
            model.fit(X_train, y_train_cat)
            preds = model.predict(X_test)
            val_accuracy = accuracy_score(y_test_cat, preds)
            print(f"{name} validation accuracy: {val_accuracy:.3f}")
            
            cv_score = None
            if cv_folds >= 2:
                cv_scores = cross_val_score(model, X_train, y_train_cat, cv=cv_folds)
                cv_score = cv_scores.mean()
                print(f"{name} CV Score: {cv_score:.3f} (+/- {cv_scores.std() * 2:.3f})")
            else:
                print(f"{name} validation accuracy: {val_accuracy:.3f}")
            
            score_to_compare = cv_score if cv_score is not None else val_accuracy
            if (score_to_compare > best_score) or (
                np.isclose(score_to_compare, best_score) and val_accuracy > best_val_accuracy
            ):
                best_score = score_to_compare
                best_model = model
                best_name = name
                best_cv_score = cv_score
                best_predictions = preds
                best_val_accuracy = val_accuracy
        
        self.model = best_model
        if best_predictions is None:
            best_predictions = self.model.predict(X_test)
        
        y_pred_cat = best_predictions
        y_pred_proba = self.model.predict_proba(X_test)
        
        # Calculate metrics
        accuracy = accuracy_score(y_test_cat, y_pred_cat)
        
        metrics = {
            'model_name': best_name,
            'accuracy': accuracy,
            'cv_score': best_cv_score if best_cv_score is not None else best_score,
            'classification_report': classification_report(y_test_cat, y_pred_cat, output_dict=True),
            'confusion_matrix': confusion_matrix(y_test_cat, y_pred_cat).tolist()
        }
        
        # Save model
        self._save_model()
        
        # Save metrics to database
        self._save_model_metrics(metrics)
        
        print(f"Best model: {best_name} with accuracy: {accuracy:.3f}")
        return metrics
    
    
    def _score_to_category(self, scores: np.ndarray) -> List[str]:
        """Convert continuous distress scores to categorical levels."""
        categories = []
        for score in scores:
            if score >= 0.8:
                categories.append('Critical')
            elif score >= 0.6:
                categories.append('High')
            elif score >= 0.4:
                categories.append('Moderate')
            elif score >= 0.2:
                categories.append('Low')
            else:
                categories.append('Normal')
        return categories
    
    def _category_to_score(self, category: str) -> float:
        """Convert categorical distress level back to continuous score."""
        score_mapping = {
            'Critical': 0.9,
            'High': 0.7,
            'Moderate': 0.5,
            'Low': 0.3,
            'Normal': 0.1
        }
        return score_mapping.get(category, 0.1)
    
    def _adjust_score_for_context(self, text: str, distress_score: float, distress_level: str):
        text_lower = text.lower()

        positive = [
            "fine", "okay", "ok", "good", "well", "alright",
            "otherwise fine", "doing well", "feeling better", 
            "manageable", "under control"
        ]
        mild_symptoms = [
            "tired", "a bit tired", "slightly tired", "sleepy",
            "little dizzy", "slightly dizzy", "kind of", "sort of"
        ]

        has_positive = any(p in text_lower for p in positive)
        has_mild = any(m in text_lower for m in mild_symptoms)

        # *** STRONG DOWNGRADE ***
        if has_mild and has_positive:
            return 0.15, "Normal"   # always downgrade to normal
    
        # Mild-only case
        if has_mild and distress_score < 0.6:
            return min(distress_score, 0.25), "Low"
        return distress_score, distress_level
    
    def _apply_high_severity_overrides(self, text: str, distress_score: float, distress_level: str):
        text_lower = text.lower()

        critical_keywords = [
            "can't breathe", "cannot breathe", "breathing problem",
            "severe chest pain", "heart attack", "stroke", 
            "unconscious", "passed out", "bleeding heavily"
        ]

        if any(p in text_lower for p in critical_keywords):
            return 0.95, "Critical"

    # High severity but not lethal
        high_keywords = [
            "fell badly", "can't move", "broken", "severe dizziness",
            "panic attack", "urgent help"
        ]

        if any(p in text_lower for p in high_keywords):
            return max(0.75, distress_score), "High"

        # Repeated pleads for help
        if text_lower.count("help") >= 2:
            return max(0.7, distress_score), "High"

        return distress_score, distress_level

    def predict(self, text: str) -> Tuple[float, str, float, Optional[str], Optional[float]]:
        """
        Predict distress level for given text with sentiment analysis.
        Returns: (distress_score, distress_level, confidence, sentiment_label, sentiment_confidence)
        """
        if self.model is None:
            # Fallback to rule-based if no ML model
            distress_score, distress_level, confidence = self._fallback_prediction(text)
            return distress_score, distress_level, confidence, None, None
        
        # Extract engineered features
        features = self.extract_features(text)
        numeric_vector = np.array([features.get(name, 0) for name in self.feature_names]).reshape(1, -1)
        numeric_scaled = self.scaler.transform(numeric_vector)
        
        # Generate text embeddings if vectorizer available
        feature_vector = numeric_scaled
        if self.vectorizer is not None:
            text_vector_sparse = self.vectorizer.transform([text])
            if self.text_reducer is not None:
                text_vector_dense = self.text_reducer.transform(text_vector_sparse)
            else:
                text_vector_dense = text_vector_sparse.toarray()
            feature_vector = np.hstack([numeric_scaled, text_vector_dense])
        
        # Get sentiment prediction and confidence
        sentiment_label, sentiment_confidence = self._get_sentiment_prediction(feature_vector)
        
        # Check sentiment-based thresholds first
        distress_detected, distress_score, distress_level = self._check_sentiment_thresholds(
            sentiment_label, sentiment_confidence
        )
        
        if not distress_detected:
            # Use original model prediction
            distress_level = self.model.predict(feature_vector)[0]
            confidence = np.max(self.model.predict_proba(feature_vector)[0])
            distress_score = self._category_to_score(distress_level)
        else:
            # Use sentiment-based distress detection
            confidence = sentiment_confidence
        
        # Post-process: adjust score based on contextual cues
        distress_score, distress_level = self._adjust_score_for_context(text, distress_score, distress_level)
        distress_score, distress_level = self._apply_high_severity_overrides(text, distress_score, distress_level)
        
        # Log prediction
        self._log_prediction(text, distress_level, distress_score, confidence)
        
        return distress_score, distress_level, confidence, sentiment_label, sentiment_confidence
    
    def _get_sentiment_prediction(self, feature_vector):
    # Your model is NOT a sentiment model, so return "none"
        return "none", 0.0
    
    def _check_sentiment_thresholds(self, sentiment_label, confidence):
        # Your model is NOT a sentiment model, so return False
        return False, 0.0, "Normal"
    
    def _fallback_prediction(self, text: str) -> Tuple[float, str, float]:
        """Fallback to rule-based prediction if ML model not available."""
        from app.services.health_monitor_agent import HealthMonitorAgent
        health_agent = HealthMonitorAgent()
        distress_score = health_agent.analyze(text)
        distress_level = self._score_to_category([distress_score])[0]
        return distress_score, distress_level, 0.5  # Low confidence for fallback
    
    def _save_model(self):
        """Save trained model, scaler, vectorizer, and metadata."""
        if self.model is not None:
            joblib.dump(self.model, self.model_path)
            joblib.dump(self.scaler, self.scaler_path)
            if self.vectorizer is not None:
                joblib.dump(self.vectorizer, self.vectorizer_path)
            if self.text_reducer is not None:
                joblib.dump(self.text_reducer, self.text_reducer_path)
            feature_names_path = Path("models/feature_names.pkl")
            joblib.dump(self.feature_names, feature_names_path)
            print(f"Model saved to {self.model_path}")
    
    def _load_model(self):
        """Load existing model and vectorizer."""
        try:
            if self.model_path.exists() and self.scaler_path.exists():
                self.model = joblib.load(self.model_path)
                self.scaler = joblib.load(self.scaler_path)
                if self.vectorizer_path.exists():
                    self.vectorizer = joblib.load(self.vectorizer_path)
                if self.text_reducer_path.exists():
                    self.text_reducer = joblib.load(self.text_reducer_path)
                # Load feature names
                feature_names_path = Path("models/feature_names.pkl")
                if feature_names_path.exists():
                    self.feature_names = joblib.load(feature_names_path)
                print(f"Model loaded from {self.model_path}")
        except Exception as e:
            print(f"Could not load model: {e}")
            self.model = None
    
    def _save_model_metrics(self, metrics: Dict):
        """Save model metrics to database."""
        with get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO ml_models 
                (model_name, model_version, model_type, model_path, accuracy, 
                 precision, recall, f1_score, created_at, is_active)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                metrics['model_name'],
                self.model_version,
                'text_classifier',
                str(self.model_path),
                metrics['accuracy'],
                metrics['classification_report'].get('weighted avg', {}).get('precision', 0),
                metrics['classification_report'].get('weighted avg', {}).get('recall', 0),
                metrics['classification_report'].get('weighted avg', {}).get('f1-score', 0),
                datetime.now(),
                True
            ))
    
    def _log_prediction(self, text: str, distress_level: str, distress_score: float, confidence: float):
        """Log prediction to database."""
        features = self.extract_features(text)
        
        with get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO distress_predictions 
                (user_id, text, predicted_level, predicted_score, confidence, 
                 model_version, features_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                'system',  # Default user_id for system predictions
                text,
                distress_level,
                distress_score,
                confidence,
                self.model_version,
                json.dumps(features),
                datetime.now()
            ))
    
    def add_training_sample(self, text: str, distress_level: str, distress_score: float, user_id: str = None):
        """Add a new training sample to the database."""
        features = self.extract_features(text)
        
        with get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO distress_training_data 
                (text, distress_level, distress_score, features_json, user_id, source)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                text,
                distress_level,
                distress_score,
                json.dumps(features),
                user_id,
                'manual'
            ))
    
    def get_model_performance(self) -> Dict:
        """Get current model performance metrics."""
        with get_conn() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT accuracy, precision, recall, f1_score, created_at
                FROM ml_models 
                WHERE is_active = TRUE
                ORDER BY created_at DESC
                LIMIT 1
            """)
            result = cursor.fetchone()
            
            if result:
                return {
                    'accuracy': result[0],
                    'precision': result[1],
                    'recall': result[2],
                    'f1_score': result[3],
                    'last_trained': result[4]
                }
            return {}
