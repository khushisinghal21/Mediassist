# Voice Distress Detection Setup Guide

This guide explains how to set up and use the voice-based distress detection system using Wav2Vec2 + Logistic Regression.

## Overview

The voice distress detection system:
1. **Extracts features** from audio using pretrained Wav2Vec2 model (768-dim embeddings)
2. **Classifies distress** using a trained Logistic Regression model
3. **Combines** voice and text distress scores for more accurate detection

## Architecture

```
Voice Input (Audio) 
    ↓
Wav2Vec2 (Pretrained) → 768-dim Feature Embedding
    ↓
Logistic Regression (Trained) → Distress / No Distress
    ↓
Combined with Text Distress Score → Final Distress Detection
```

## Installation

The required dependencies are already in `requirements.txt`:
- `torch>=2.0.0`
- `torchaudio>=2.0.0`
- `transformers==4.44.2`
- `scikit-learn==1.5.1`
- `tqdm>=4.65.0`

Install them:
```bash
pip install -r requirements.txt
```

## Training the Model

### 1. Prepare Training Data

Organize your audio files in the following structure:

```
voice_data/
    distress/
        audio1.wav
        audio2.wav
        ...
    normal/
        audio1.wav
        audio2.wav
        ...
```

**Requirements:**
- Audio files should be in WAV or MP3 format
- Recommended: 16kHz sample rate (will be resampled automatically)
- Minimum: 10-20 samples per class for initial training
- Ideal: 50+ samples per class for better accuracy

**Tips for collecting data:**
- **Distress samples**: Record audio of people expressing distress, pain, fear, panic, etc.
- **Normal samples**: Record normal conversation, greetings, casual speech
- Try to match recording conditions (same microphone, similar environment)

### 2. Train the Model

Run the training script:

```bash
python train_voice_distress.py --data_dir ./voice_data --output models/voice_distress_lr.pkl
```

**Arguments:**
- `--data_dir`: Path to directory containing `distress/` and `normal/` subdirectories
- `--output`: Output path for trained model (default: `models/voice_distress_lr.pkl`)
- `--test_size`: Test set size (default: 0.2)

**Example:**
```bash
python train_voice_distress.py \
    --data_dir ./voice_data \
    --output models/voice_distress_lr.pkl \
    --test_size 0.2
```

### 3. Training Output

The script will:
1. Load Wav2Vec2 model (first run downloads ~300MB)
2. Extract features from all audio files
3. Train Logistic Regression model
4. Evaluate on test set
5. Save model to specified path

**Expected output:**
```
⏳ Loading Wav2Vec2 model...
✅ Wav2Vec2 model loaded!

📂 Loading distress samples from voice_data/distress...
Processing distress: 100%|████████| 25/25 [00:45<00:00,  1.8s/file]

📂 Loading normal samples from voice_data/normal...
Processing normal: 100%|████████| 25/25 [00:42<00:00,  1.7s/file]

✅ Loaded 50 samples:
   - Distress: 25 samples
   - Normal: 25 samples

📊 Dataset split:
   - Training: 40 samples
   - Testing: 10 samples

🔧 Training Logistic Regression model...
📊 Evaluating model...

✅ Model Accuracy: 0.9000

📋 Classification Report:
              precision    recall  f1-score   support

      Normal       0.89      0.89      0.89         9
     Distress       0.91      0.91      0.91        11

    accuracy                           0.90        20
   macro avg       0.90      0.90      0.90        20
weighted avg       0.90      0.90      0.90        20

💾 Model saved to: models/voice_distress_lr.pkl
```

## Usage

### Automatic Integration

The voice distress detector is **automatically integrated** into the `/chat/speech` endpoint. When users send voice input:

1. Audio is analyzed for voice distress
2. Audio is transcribed to text
3. Text is analyzed for text-based distress
4. Both scores are combined (60% voice, 40% text)
5. Final distress score triggers alerts if needed

### Manual Usage

You can also use the detector directly:

```python
from app.services.voice_distress_detector import VoiceDistressDetector

# Initialize detector
detector = VoiceDistressDetector(model_path="models/voice_distress_lr.pkl")

# Read audio file
with open("audio.wav", "rb") as f:
    audio_data = f.read()

# Predict distress
result = detector.predict(audio_data)

print(f"Distress detected: {result['is_distress']}")
print(f"Distress probability: {result['distress_probability']:.2f}")
print(f"Normal probability: {result['normal_probability']:.2f}")
print(f"Confidence: {result['confidence']:.2f}")
```

## How It Works

### 1. Feature Extraction (Wav2Vec2)

- Uses pretrained `facebook/wav2vec2-base-960h` model
- Extracts 768-dimensional feature embeddings
- Handles audio resampling and preprocessing automatically
- Mean pooling over sequence length for fixed-size features

### 2. Classification (Logistic Regression)

- Trained on your labeled data
- Binary classification: Distress (1) vs Normal (0)
- Uses class balancing to handle imbalanced datasets
- Outputs probability scores for both classes

### 3. Score Combination

When voice input is detected:
- **Voice distress score**: From Wav2Vec2 + LR model (0-1)
- **Text distress score**: From emotion/keyword analysis (0-1)
- **Combined score**: `(voice * 0.6) + (text * 0.4)`

This gives more weight to voice features since they're more direct indicators of distress.

## API Response

When using `/chat/speech` endpoint, the response includes voice distress information:

```json
{
  "reply": "I'm here to help...",
  "meta": {
    "input_type": "speech",
    "transcribed_text": "I feel really scared",
    "voice_distress": {
      "voice_distress_detected": true,
      "voice_distress_probability": 0.85,
      "voice_confidence": 0.70
    },
    "health": {
      "distress_score": 0.78
    },
    "combined_distress_score": 0.81
  }
}
```

## Troubleshooting

### Model Not Found Error

If you see:
```
⚠️ No trained model found at models/voice_distress_lr.pkl
```

**Solution**: Train the model first using `train_voice_distress.py`

### Low Accuracy

If model accuracy is low (<70%):
- **More training data**: Collect more samples (aim for 50+ per class)
- **Better data quality**: Ensure clear audio recordings
- **Balanced dataset**: Equal number of distress and normal samples
- **Check audio format**: Ensure WAV/MP3 files are valid

### Slow Feature Extraction

Wav2Vec2 feature extraction can be slow:
- **First run**: Downloads model (~300MB) - takes time
- **Subsequent runs**: Uses cached model - faster
- **GPU acceleration**: Automatically uses GPU if available
- **Batch processing**: Consider batching for training

### Audio Format Issues

If you get audio loading errors:
- **Supported formats**: WAV, MP3
- **Sample rate**: Any (will be resampled to 16kHz)
- **Channels**: Mono or stereo (will be converted to mono)
- **Duration**: Any length (Wav2Vec2 handles variable lengths)

## Best Practices

1. **Regular Retraining**: Retrain model periodically with new data
2. **Data Quality**: Use high-quality audio recordings
3. **Diverse Samples**: Include various speakers, accents, and conditions
4. **Validation**: Always validate on held-out test set
5. **Monitoring**: Monitor false positive/negative rates in production

## Next Steps

1. Collect training data (distress and normal audio samples)
2. Train the model using `train_voice_distress.py`
3. Test with sample audio files
4. Deploy and monitor performance
5. Retrain periodically with new data

## Support

For issues or questions:
- Check logs in console for detailed error messages
- Verify model file exists at `models/voice_distress_lr.pkl`
- Ensure audio files are in correct format
- Review training script output for accuracy metrics

