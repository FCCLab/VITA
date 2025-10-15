#!/usr/bin/env python3
"""
Audio Recorder Module - Dedicated audio recording functionality for VITA Go2

This module contains the AudioRecorder class for recording audio input.
"""

import threading
import numpy as np
import logging
import os
import time
from datetime import datetime

# Import constants from the main constants module
from go2_app.constants import (
    SAMPLE_RATE,
    CHUNK_SIZE,
    CHUNK_DURATION,
    INPUT_DEVICE_INDEX,
    RECORDING_SAVE_ENABLED,
    RECORDING_SAVE_INTERVAL
)

# Import device detection functions
from go2_app.audio.audio_player import (
    find_blink500b2_by_pulseaudio_name,
    find_blink500b2_device,
    find_default_input_device,
    get_class_logger
)

# Audio Library Imports and Availability Checks
try:
    # Audio recording
    import pyaudio
except ImportError:
    print("⚠️  Warning: pyaudio not installed. Microphone recording disabled.")


class AudioRecorder:
    """Audio recording functionality."""
    
    def __init__(self, device_index=None, save_enabled=False, save_interval=20):
        self.device_index = device_index
        self.save_enabled = save_enabled
        self.save_interval = save_interval
        self.recording_buffer = []
        self.recording_start_time = None
        self.recording_lock = threading.Lock()
        self.logger = get_class_logger('AudioRecorder')
        self.p = None
        self.stream = None
        self.is_recording = False
        self.device_sample_rate = None  # actual device rate used by stream
        
        # Initialize audio system
        self._initialize_audio()
    
    def _initialize_audio(self):
        """Initialize the audio recording system."""
        try:
            import pyaudio
            self.p = pyaudio.PyAudio()
        except ImportError:
            self.logger.error("❌ PyAudio not available - cannot initialize audio recording")
            return
        
        # Determine which device to use - require Blink500B2, no fallback
        if self.device_index is None:
            # Always try to find Blink500B2+ device first
            self.device_index = find_blink500b2_by_pulseaudio_name()
            if self.device_index is None:
                self.device_index = find_blink500b2_device()

        # If Blink500B2 not found, fail fast (no fallback allowed)
        if self.device_index is None:
            self.logger.fatal("❌ FATAL: Blink500B2 microphone not found; recording requires Blink500B2 present")
            raise RuntimeError("Blink500B2 microphone not found")
        
        # Determine device sample rate (Blink uses 48kHz)
        device_info = self.p.get_device_info_by_index(self.device_index)
        device_name = device_info.get('name', '')
        default_rate = int(device_info.get('defaultSampleRate', SAMPLE_RATE))
        if 'Blink500B2' in device_name:
            self.device_sample_rate = 48000
            self.logger.info(f"🎤 Blink500B2 detected - using native sample rate: {self.device_sample_rate}Hz")
        else:
            self.device_sample_rate = default_rate or SAMPLE_RATE
            self.logger.info(f"🎤 Using device sample rate: {self.device_sample_rate}Hz")

        # Compute frames per buffer at device rate
        device_chunk_size = max(1, int(self.device_sample_rate * CHUNK_DURATION))

        # Create audio stream at the device rate
        self.stream = self.p.open(
            format=pyaudio.paFloat32,
            channels=1,
            rate=self.device_sample_rate,
            input=True,
            input_device_index=self.device_index,
            frames_per_buffer=device_chunk_size
        )
        
        self.logger.info(f"🎤 Audio recording initialized with device: {device_name} (index: {self.device_index}) at {self.device_sample_rate}Hz")
        
    
    def start_recording(self):
        """Start audio recording."""
        if self.stream is None:
            self.logger.error("❌ Audio stream not initialized - cannot start recording")
            return False
        
        self.is_recording = True
        self.recording_start_time = time.time()
        self.recording_buffer = []
        self.logger.info("🎤 Started audio recording")
        return True
    
    def stop_recording(self):
        """Stop audio recording."""
        self.is_recording = False
        self.logger.info("🎤 Stopped audio recording")
        
        # Save recording if enabled
        if self.save_enabled and self.recording_buffer:
            self._save_recording()
    
    def read_audio_chunk(self):
        """Read a chunk of audio data."""
        if not self.is_recording or self.stream is None:
            return None
        
        try:
            # Read audio data from stream using device chunk size
            device_chunk_size = max(1, int(self.device_sample_rate * CHUNK_DURATION))
            audio_data = self.stream.read(device_chunk_size, exception_on_overflow=False)
            
            # Convert to numpy array at device rate
            audio_array = np.frombuffer(audio_data, dtype=np.float32)

            # Resample to application SAMPLE_RATE if needed
            if self.device_sample_rate and self.device_sample_rate != SAMPLE_RATE:
                try:
                    # Use NumPy interpolation to avoid SciPy dependency
                    src_len = len(audio_array)
                    dst_len = max(1, int(round(src_len * SAMPLE_RATE / self.device_sample_rate)))
                    if dst_len != src_len:
                        x = np.linspace(0.0, 1.0, num=src_len, endpoint=False, dtype=np.float32)
                        xp = np.linspace(0.0, 1.0, num=dst_len, endpoint=False, dtype=np.float32)
                        audio_array = np.interp(xp, x, audio_array).astype(np.float32)
                except Exception as e:
                    self.logger.warning(f"⚠️ Resampling failed ({self.device_sample_rate}->${SAMPLE_RATE}): {e}; using original audio")
            
            # Add to recording buffer if recording (buffer is maintained at SAMPLE_RATE)
            if self.is_recording:
                self._add_to_recording_buffer(audio_array)
            
            return audio_array.tolist()
            
        except Exception as e:
            self.logger.error(f"❌ Error reading audio chunk: {e}")
            return None
    
    def _restart_audio_device(self):
        """Restart the audio device (useful for device reconnection)."""
        self.logger.info("🔄 Restarting audio device...")
        
        # Close existing stream
        if self.stream is not None:
            try:
                self.stream.close()
            except:
                pass
            self.stream = None
        
        # Reinitialize audio system
        self._initialize_audio()
        
        if self.stream is not None:
            self.logger.info("✅ Audio device restarted successfully")
            return True
        else:
            self.logger.error("❌ Failed to restart audio device")
            return False
    
    def _add_to_recording_buffer(self, audio_data):
        """Add audio data to the recording buffer."""
        with self.recording_lock:
            self.recording_buffer.extend(audio_data)
            
            # Check if we should save the recording
            if self.save_enabled and self.recording_start_time:
                elapsed_time = time.time() - self.recording_start_time
                if elapsed_time >= self.save_interval:
                    self._save_recording()
                    self.recording_buffer = []
                    self.recording_start_time = time.time()
    
    def _save_recording(self):
        """Save the current recording to a file."""
        if not self.recording_buffer:
            return
        
        try:
            # Create recordings directory
            os.makedirs('./recordings', exist_ok=True)
            
            # Generate filename with timestamp
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f'./recordings/recording_{timestamp}.wav'
            
            # Save as WAV file
            import wave
            with wave.open(filename, 'wb') as wav_file:
                wav_file.setnchannels(1)  # Mono
                wav_file.setsampwidth(2)  # 16-bit
                wav_file.setframerate(SAMPLE_RATE)
                
                # Convert float32 to int16
                audio_int16 = (np.array(self.recording_buffer) * 32767).astype(np.int16)
                wav_file.writeframes(audio_int16.tobytes())
            
            self.logger.info(f"💾 Saved recording to {filename} ({len(self.recording_buffer)} samples)")
            
        except Exception as e:
            self.logger.error(f"❌ Error saving recording: {e}")
    
    def cleanup(self):
        """Clean up audio resources."""
        if self.stream is not None:
            try:
                self.stream.close()
            except:
                pass
            self.stream = None
        
        if self.p is not None:
            try:
                self.p.terminate()
            except:
                pass
            self.p = None
        
        self.logger.info("🧹 Audio recorder cleaned up")
