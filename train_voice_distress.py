"""
Training Script for Voice Distress Detection
---------------------------------------------
Trains a Logistic Regression model on Wav2Vec2 features extracted from audio files.

Usage:
    python train_voice_distress.py --data_dir ./voice_data --output models/voice_distress_lr.pkl

Data Structure:
    voice_data/
        distress/
            audio1.wav
            audio2.wav
            ...
        normal/
            audio1.wav
            audio2.wav
            ...
"""

import os
import argparse
import numpy as np
from pathlib import Path
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score
import joblib
from tqdm import tqdm
import torch
import librosa
from transformers import Wav2Vec2Processor, Wav2Vec2Model

# Load pretrained Wav2Vec2 model
print("⏳ Loading Wav2Vec2 model...")
processor = Wav2Vec2Processor.from_pretrained("facebook/wav2vec2-base")
model = Wav2Vec2Model.from_pretrained("facebook/wav2vec2-base")
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model.to(device)
model.eval()
print("✅ Wav2Vec2 model loaded!")


def extract_embedding(audio_path: str) -> np.ndarray:
    """Extract 768-dim embedding from audio file using Wav2Vec2."""
    try:
        # Load audio with librosa (converts to 16kHz automatically)
        y, sr = librosa.load(audio_path, sr=16000)
        
        # Process with Wav2Vec2
        inputs = processor(y, sampling_rate=sr, return_tensors="pt")
        inputs = {k: v.to(device) for k, v in inputs.items()}
        
        # Extract features
        with torch.no_grad():
            output = model(**inputs).last_hidden_state.mean(dim=1)  # 768-dim
        
        return output.cpu().numpy()[0]
    except Exception as e:
        print(f"⚠️ Error processing {audio_path}: {e}")
        return None


def load_dataset(data_dir: str) -> tuple:
    """
    Load audio files from directory structure:
        data_dir/
            distress/  (label: 1)
            normal/    (label: 0)
    
    Returns:
        X: Feature matrix (n_samples, 768)
        y: Labels (n_samples,)
    """
    data_dir = Path(data_dir)
    distress_dir = data_dir / "distress"
    normal_dir = data_dir / "normal"
    
    if not distress_dir.exists():
        raise ValueError(f"Distress directory not found: {distress_dir}")
    if not normal_dir.exists():
        raise ValueError(f"Normal directory not found: {normal_dir}")
    
    X, y = [], []
    
    # Load distress samples (label: 1)
    print(f"\n📂 Loading distress samples from {distress_dir}...")
    distress_files = list(distress_dir.glob("*.wav")) + list(distress_dir.glob("*.mp3"))
    for audio_file in tqdm(distress_files, desc="Processing distress"):
        emb = extract_embedding(str(audio_file))
        if emb is not None:
            X.append(emb)
            y.append(1)
    
    # Load normal samples (label: 0)
    print(f"\n📂 Loading normal samples from {normal_dir}...")
    normal_files = list(normal_dir.glob("*.wav")) + list(normal_dir.glob("*.mp3"))
    for audio_file in tqdm(normal_files, desc="Processing normal"):
        emb = extract_embedding(str(audio_file))
        if emb is not None:
            X.append(emb)
            y.append(0)
    
    X = np.array(X)
    y = np.array(y)
    
    print(f"\n✅ Loaded {len(X)} samples:")
    print(f"   - Distress: {np.sum(y == 1)} samples")
    print(f"   - Normal: {np.sum(y == 0)} samples")
    
    return X, y


def train_model(X_train: np.ndarray, y_train: np.ndarray, 
                X_test: np.ndarray, y_test: np.ndarray,
                output_path: str):
    """Train Logistic Regression model and save it."""
    print("\n🔧 Training Logistic Regression model...")
    
    clf = LogisticRegression(max_iter=300, random_state=42, class_weight='balanced')
    clf.fit(X_train, y_train)
    
    # Evaluate
    print("\n📊 Evaluating model...")
    y_pred = clf.predict(X_test)
    accuracy = accuracy_score(y_test, y_pred)
    
    print(f"\n✅ Model Accuracy: {accuracy:.4f}")
    print("\n📋 Classification Report:")
    print(classification_report(y_test, y_pred, target_names=["Normal", "Distress"]))
    
    print("\n📊 Confusion Matrix:")
    cm = confusion_matrix(y_test, y_pred)
    print(f"                Predicted")
    print(f"              Normal  Distress")
    print(f"Actual Normal    {cm[0,0]:4d}     {cm[0,1]:4d}")
    print(f"       Distress  {cm[1,0]:4d}     {cm[1,1]:4d}")
    
    # Save model
    os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else ".", exist_ok=True)
    joblib.dump(clf, output_path)
    print(f"\n💾 Model saved to: {output_path}")
    
    return clf


def main():
    parser = argparse.ArgumentParser(description="Train voice distress detection model")
    parser.add_argument(
        "--data_dir",
        type=str,
        required=True,
        help="Directory containing 'distress/' and 'normal/' subdirectories with audio files"
    )
    parser.add_argument(
        "--output",
        type=str,
        default="models/voice_distress_lr.pkl",
        help="Output path for trained model (default: models/voice_distress_lr.pkl)"
    )
    parser.add_argument(
        "--test_size",
        type=float,
        default=0.2,
        help="Test set size (default: 0.2)"
    )
    
    args = parser.parse_args()
    
    # Load dataset
    X, y = load_dataset(args.data_dir)
    
    if len(X) == 0:
        print("❌ No valid audio files found!")
        return
    
    # Split train/test
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=args.test_size, random_state=42, stratify=y
    )
    
    print(f"\n📊 Dataset split:")
    print(f"   - Training: {len(X_train)} samples")
    print(f"   - Testing: {len(X_test)} samples")
    
    # Train model
    train_model(X_train, y_train, X_test, y_test, args.output)
    
    print("\n✅ Training complete!")


if __name__ == "__main__":
    main()
