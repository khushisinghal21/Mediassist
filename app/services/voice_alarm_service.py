"""
Voice Alarm Service for MediAssist
Provides text-to-speech and alarm sound functionality for medication reminders.
"""

import os
import threading
import time
from typing import Optional
import tempfile
from pathlib import Path

try:
    import pyttsx3
    PYTTSX3_AVAILABLE = True
except ImportError:
    PYTTSX3_AVAILABLE = False

try:
    from gtts import gTTS
    import pygame
    GTTS_AVAILABLE = True
except ImportError:
    GTTS_AVAILABLE = False


class VoiceAlarmService:
    """Service for providing voice alarms and text-to-speech for medication reminders."""
    
    def __init__(self):
        self.sounds_dir = Path("app/static/sounds")
        self.sounds_dir.mkdir(exist_ok=True)
        
        # Initialize pygame for sound playback
        if GTTS_AVAILABLE:
            pygame.mixer.init()
        
        # Initialize pyttsx3 engine
        self.tts_engine = None
        if PYTTSX3_AVAILABLE:
            try:
                self.tts_engine = pyttsx3.init()
                # Configure voice settings
                voices = self.tts_engine.getProperty('voices')
                if voices:
                    # Try to use a female voice for better clarity
                    for voice in voices:
                        if 'female' in voice.name.lower() or 'zira' in voice.name.lower():
                            self.tts_engine.setProperty('voice', voice.id)
                            break
                
                # Set speech rate (slower for elderly users)
                self.tts_engine.setProperty('rate', 150)  # Default is usually 200
                # Set volume (0.0 to 1.0)
                self.tts_engine.setProperty('volume', 0.9)
            except Exception as e:
                print(f"[VoiceAlarm] Failed to initialize pyttsx3: {e}")
                self.tts_engine = None
        
        # Create alarm sound if it doesn't exist
        self._create_alarm_sound()
    
    def _create_alarm_sound(self):
        """Create a simple alarm sound using pygame."""
        if not GTTS_AVAILABLE:
            return
        
        alarm_path = self.sounds_dir / "alarm.wav"
        if alarm_path.exists():
            return
        
        try:
            import numpy as np
            
            # Generate a simple beep sound
            sample_rate = 22050
            duration = 0.5  # 500ms
            frequency = 800  # 800 Hz beep
            
            # Generate sine wave
            t = np.linspace(0, duration, int(sample_rate * duration), False)
            wave = np.sin(frequency * 2 * np.pi * t)
            
            # Apply fade in/out to avoid clicks
            fade_samples = int(0.1 * sample_rate)  # 100ms fade
            wave[:fade_samples] *= np.linspace(0, 1, fade_samples)
            wave[-fade_samples:] *= np.linspace(1, 0, fade_samples)
            
            # Convert to 16-bit integers
            wave = (wave * 32767).astype(np.int16)
            
            # Create stereo sound
            stereo_wave = np.array([wave, wave]).T
            
            # Save as WAV file
            import wave as wave_module
            with wave_module.open(str(alarm_path), 'wb') as wav_file:
                wav_file.setnchannels(2)  # Stereo
                wav_file.setsampwidth(2)  # 16-bit
                wav_file.setframerate(sample_rate)
                wav_file.writeframes(stereo_wave.tobytes())
            
            print(f"[VoiceAlarm] Created alarm sound: {alarm_path}")
            
        except ImportError:
            # If numpy is not available, create a simple beep using pygame
            self._create_simple_beep(alarm_path)
        except Exception as e:
            print(f"[VoiceAlarm] Failed to create alarm sound: {e}")
            self._create_simple_beep(alarm_path)
    
    def _create_simple_beep(self, alarm_path: Path):
        """Create a simple beep using pygame (fallback method)."""
        try:
            # Create a simple beep sound
            sample_rate = 22050
            duration = 0.5
            frequency = 800
            
            # Generate a simple tone
            frames = int(duration * sample_rate)
            arr = []
            for i in range(frames):
                time_val = float(i) / sample_rate
                arr.append([int(32767 * 0.3 * (1 if (int(time_val * frequency * 2) % 2) else -1))])
            
            # Convert to bytes
            import struct
            sound_bytes = b''.join(struct.pack('<h', frame[0]) for frame in arr)
            
            # Save as WAV
            import wave as wave_module
            with wave_module.open(str(alarm_path), 'wb') as wav_file:
                wav_file.setnchannels(1)  # Mono
                wav_file.setsampwidth(2)  # 16-bit
                wav_file.setframerate(sample_rate)
                wav_file.writeframes(sound_bytes)
            
            print(f"[VoiceAlarm] Created simple beep: {alarm_path}")
            
        except Exception as e:
            print(f"[VoiceAlarm] Failed to create simple beep: {e}")
    
    def play_alarm_sound(self):
        """Play the alarm sound."""
        if not GTTS_AVAILABLE:
            print("[VoiceAlarm] pygame not available, cannot play alarm sound")
            return False
        
        alarm_path = self.sounds_dir / "alarm.wav"
        if not alarm_path.exists():
            print(f"[VoiceAlarm] Alarm sound not found: {alarm_path}")
            return False
        
        try:
            pygame.mixer.music.load(str(alarm_path))
            pygame.mixer.music.play()
            
            # Wait for sound to finish
            while pygame.mixer.music.get_busy():
                time.sleep(0.1)
            
            return True
        except Exception as e:
            print(f"[VoiceAlarm] Failed to play alarm sound: {e}")
            return False
    
    def speak_text_local(self, text: str) -> bool:
        """Speak text using local TTS engine (pyttsx3)."""
        if not self.tts_engine:
            print("[VoiceAlarm] Local TTS engine not available")
            return False
        
        try:
            # Run TTS in a separate thread to avoid blocking
            def speak():
                self.tts_engine.say(text)
                self.tts_engine.runAndWait()
            
            thread = threading.Thread(target=speak)
            thread.start()
            thread.join(timeout=10)  # 10 second timeout
            
            return True
        except Exception as e:
            print(f"[VoiceAlarm] Local TTS failed: {e}")
            return False
    
    def speak_text_cloud(self, text: str) -> bool:
        """Speak text using cloud TTS (gTTS)."""
        if not GTTS_AVAILABLE:
            print("[VoiceAlarm] Cloud TTS not available")
            return False
        
        try:
            # Create temporary file for audio
            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as temp_file:
                temp_path = temp_file.name
            
            # Generate speech
            tts = gTTS(text=text, lang='en', slow=True)  # Slow for elderly users
            tts.save(temp_path)
            
            # Play the audio
            pygame.mixer.music.load(temp_path)
            pygame.mixer.music.play()
            
            # Wait for playback to finish
            while pygame.mixer.music.get_busy():
                time.sleep(0.1)
            
            # Clean up temporary file
            os.unlink(temp_path)
            
            return True
        except Exception as e:
            print(f"[VoiceAlarm] Cloud TTS failed: {e}")
            # Clean up temporary file if it exists
            try:
                if 'temp_path' in locals():
                    os.unlink(temp_path)
            except:
                pass
            return False
    
    def speak_text(self, text: str, prefer_cloud: bool = False) -> bool:
        """Speak text using available TTS method."""
        if prefer_cloud and GTTS_AVAILABLE:
            if self.speak_text_cloud(text):
                return True
            # Fallback to local if cloud fails
            return self.speak_text_local(text)
        else:
            if self.speak_text_local(text):
                return True
            # Fallback to cloud if local fails
            return self.speak_text_cloud(text)
    
    def play_alarm_and_speak(self, text: str, prefer_cloud: bool = False) -> bool:
        """Play alarm sound followed by voice message."""
        print(f"[VoiceAlarm] 🔔 Playing alarm and speaking: {text}")
        
        # Play alarm sound first
        alarm_success = self.play_alarm_sound()
        
        # Small delay between alarm and speech
        time.sleep(0.5)
        
        # Speak the text
        speech_success = self.speak_text(text, prefer_cloud)
        
        return alarm_success or speech_success
    
    def test_voice_system(self):
        """Test the voice alarm system."""
        print("[VoiceAlarm] Testing voice alarm system...")
        
        # Test alarm sound
        print("Testing alarm sound...")
        self.play_alarm_sound()
        
        time.sleep(1)
        
        # Test local TTS
        print("Testing local TTS...")
        self.speak_text_local("Hello, this is a test of the local voice system.")
        
        time.sleep(2)
        
        # Test cloud TTS
        if GTTS_AVAILABLE:
            print("Testing cloud TTS...")
            self.speak_text_cloud("Hello, this is a test of the cloud voice system.")
        
        time.sleep(2)
        
        # Test combined alarm and speech
        print("Testing combined alarm and speech...")
        self.play_alarm_and_speak("This is a complete test of the voice alarm system for MediAssist.")
        
        print("[VoiceAlarm] Voice system test completed!")
    
    def get_system_status(self) -> dict:
        """Get the status of available voice systems."""
        return {
            "local_tts": PYTTSX3_AVAILABLE and self.tts_engine is not None,
            "cloud_tts": GTTS_AVAILABLE,
            "sound_playback": GTTS_AVAILABLE,
            "alarm_sound_exists": (self.sounds_dir / "alarm.wav").exists(),
            "sounds_directory": str(self.sounds_dir)
        }


# Global instance
voice_alarm = VoiceAlarmService()
