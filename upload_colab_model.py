#!/usr/bin/env python3
"""
Helper script to upload and validate a distress detection model trained in Colab.
Place your model files in the 'models/' directory and run this script.
"""

import joblib
import sys
from pathlib import Path
import numpy as np

# Required files
REQUIRED_FILES = {
    'model': 'distress_detector.pkl',
    'scaler': 'distress_scaler.pkl',
    'feature_names': 'feature_names.pkl'
}

# Optional files
OPTIONAL_FILES = {
    'vectorizer': 'distress_vectorizer.pkl',
    'text_reducer': 'distress_text_svd.pkl'
}

def validate_model_files(models_dir: Path):
    """Validate that all required model files exist and can be loaded."""
    print("🔍 Validating model files...")
    
    missing_files = []
    loaded_objects = {}
    
    # Check required files
    for key, filename in REQUIRED_FILES.items():
        filepath = models_dir / filename
        if not filepath.exists():
            missing_files.append(filename)
            print(f"❌ Missing required file: {filename}")
        else:
            try:
                obj = joblib.load(filepath)
                loaded_objects[key] = obj
                print(f"✅ Loaded {filename}")
            except Exception as e:
                print(f"❌ Error loading {filename}: {e}")
                missing_files.append(filename)
    
    # Check optional files
    for key, filename in OPTIONAL_FILES.items():
        filepath = models_dir / filename
        if filepath.exists():
            try:
                obj = joblib.load(filepath)
                loaded_objects[key] = obj
                print(f"✅ Loaded optional file: {filename}")
            except Exception as e:
                print(f"⚠️  Warning: Could not load {filename}: {e}")
        else:
            print(f"ℹ️  Optional file not found: {filename} (will use fallback)")
    
    if missing_files:
        print(f"\n❌ Missing required files: {', '.join(missing_files)}")
        return False, loaded_objects
    
    # Validate model structure
    print("\n🔍 Validating model structure...")
    
    if 'model' in loaded_objects:
        model = loaded_objects['model']
        print(f"   Model type: {type(model).__name__}")
        if hasattr(model, 'predict'):
            print("   ✅ Model has predict() method")
        if hasattr(model, 'predict_proba'):
            print("   ✅ Model has predict_proba() method")
    
    if 'scaler' in loaded_objects:
        scaler = loaded_objects['scaler']
        print(f"   Scaler type: {type(scaler).__name__}")
        if hasattr(scaler, 'transform'):
            print("   ✅ Scaler has transform() method")
    
    if 'feature_names' in loaded_objects:
        feature_names = loaded_objects['feature_names']
        if isinstance(feature_names, list):
            print(f"   ✅ Feature names: {len(feature_names)} features")
            print(f"   Sample features: {feature_names[:5]}...")
        else:
            print(f"   ⚠️  Feature names is not a list: {type(feature_names)}")
    
    if 'vectorizer' in loaded_objects:
        vectorizer = loaded_objects['vectorizer']
        print(f"   Vectorizer type: {type(vectorizer).__name__}")
    
    if 'text_reducer' in loaded_objects:
        reducer = loaded_objects['text_reducer']
        print(f"   Text reducer type: {type(reducer).__name__}")
    
    print("\n✅ All required files validated successfully!")
    return True, loaded_objects

def test_model_prediction(loaded_objects):
    """Test the model with a sample input."""
    print("\n🧪 Testing model prediction...")
    
    try:
        model = loaded_objects.get('model')
        scaler = loaded_objects.get('scaler')
        feature_names = loaded_objects.get('feature_names', [])
        vectorizer = loaded_objects.get('vectorizer')
        text_reducer = loaded_objects.get('text_reducer')
        
        if not model or not scaler or not feature_names:
            print("❌ Cannot test: missing required components")
            return False
        
        # Create a dummy feature vector
        if len(feature_names) > 0:
            # Create a sample feature vector (all zeros for testing)
            sample_features = np.zeros((1, len(feature_names)))
            sample_scaled = scaler.transform(sample_features)
            
            # If vectorizer exists, we need text input
            if vectorizer:
                test_text = "I'm feeling okay today"
                text_features = vectorizer.transform([test_text])
                if text_reducer:
                    text_features = text_reducer.transform(text_features)
                else:
                    text_features = text_features.toarray()
                
                # Combine features
                combined_features = np.hstack([sample_scaled, text_features])
            else:
                combined_features = sample_scaled
            
            # Test prediction
            prediction = model.predict(combined_features)
            probabilities = model.predict_proba(combined_features) if hasattr(model, 'predict_proba') else None
            
            print(f"   ✅ Prediction successful!")
            print(f"   Predicted class: {prediction[0]}")
            if probabilities is not None:
                print(f"   Confidence: {np.max(probabilities[0]):.3f}")
            
            return True
        else:
            print("   ⚠️  No feature names found, skipping prediction test")
            return True
            
    except Exception as e:
        print(f"   ❌ Prediction test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Main function to validate and test uploaded model."""
    models_dir = Path("models")
    
    if not models_dir.exists():
        print(f"❌ Models directory not found: {models_dir}")
        print("   Creating directory...")
        models_dir.mkdir(exist_ok=True)
    
    print("=" * 60)
    print("📦 Colab Model Upload Validator")
    print("=" * 60)
    print(f"\n📁 Checking models directory: {models_dir.absolute()}")
    print("\n📋 Expected files:")
    print("   Required:")
    for key, filename in REQUIRED_FILES.items():
        print(f"     - {filename}")
    print("   Optional:")
    for key, filename in OPTIONAL_FILES.items():
        print(f"     - {filename}")
    
    print("\n" + "=" * 60)
    
    # Validate files
    is_valid, loaded_objects = validate_model_files(models_dir)
    
    if not is_valid:
        print("\n❌ Validation failed. Please ensure all required files are present.")
        print("\n💡 To upload your Colab model:")
        print("   1. Download the model files from Colab")
        print("   2. Place them in the 'models/' directory")
        print("   3. Ensure they match the expected filenames above")
        print("   4. Run this script again to validate")
        return 1
    
    # Test prediction
    test_success = test_model_prediction(loaded_objects)
    
    if test_success:
        print("\n" + "=" * 60)
        print("✅ Model upload successful!")
        print("=" * 60)
        print("\n🚀 Your model is ready to use.")
        print("   The MLDistressDetector will automatically load it on startup.")
        print("\n💡 To test the model:")
        print("   curl -X POST http://localhost:8000/api/agents/ml/distress \\")
        print("     -H 'Content-Type: application/json' \\")
        print("     -d '{\"text\": \"I need help immediately\"}'")
        return 0
    else:
        print("\n⚠️  Model files loaded but prediction test failed.")
        print("   The model may still work, but please verify the structure.")
        return 1

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)

