#!/usr/bin/env python3
"""
Audio Player Module - Dedicated audio playback functionality for VITA Go2

This module contains all audio-related classes and functions for the Go2 voice control application.
"""

import threading
import time
import numpy as np
import logging
import os
from datetime import datetime

# Import constants from the main constants module
from go2_app.constants import *

# Audio Library Imports and Availability Checks
try:
    # Audio playback
    import simpleaudio as sa
except ImportError:
    print("⚠️  Warning: simpleaudio not installed. Audio playback disabled.")

try:
    # Audio recording
    import pyaudio
except ImportError:
    print("⚠️  Warning: pyaudio not installed. Microphone recording disabled.")

# Audio resampling
try:
    from scipy import signal
    AUDIO_RESAMPLING_AVAILABLE = True
except ImportError:
    try:
        import librosa
        AUDIO_RESAMPLING_AVAILABLE = True
    except ImportError:
        AUDIO_RESAMPLING_AVAILABLE = False
        print("⚠️  Warning: scipy or librosa not installed. Audio resampling disabled.")



# ============================================================================
# Logging Setup
# ============================================================================

def setup_logging(log_level=logging.INFO):
    """Setup logging to file in ./logs directory."""
    # Create logs directory if it doesn't exist
    os.makedirs('./logs', exist_ok=True)
    
    # Create timestamp for log filename
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    
    # Configure root logger
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler()  # Console output
        ]
    )
    
    return timestamp

# Initialize logging timestamp
log_timestamp = setup_logging()

# Import logging from the main logging module
from go2_app.logging import get_class_logger


# ============================================================================
# Audio Processing Functions
# ============================================================================

def resample_audio(audio_data, original_rate, target_rate):
    """Resample audio data from original_rate to target_rate."""
    if not AUDIO_RESAMPLING_AVAILABLE:
        raise RuntimeError("Audio resampling not available - scipy or librosa not installed")
    
    if original_rate == target_rate:
        return audio_data
    
    # Use scipy if available, otherwise librosa
    try:
        from scipy import signal
        num_samples = int(len(audio_data) * target_rate / original_rate)
        resampled = signal.resample(audio_data, num_samples)
        return resampled
    except ImportError:
        import librosa
        resampled = librosa.resample(audio_data, orig_sr=original_rate, target_sr=target_rate)
        return resampled


# ============================================================================
# Device Detection Functions
# ============================================================================

def list_audio_devices():
    """List all available audio devices."""
    try:
        import pyaudio
        p = pyaudio.PyAudio()
    except ImportError:
        print("❌ PyAudio not available - cannot list devices")
        return
    
    print("🔊 Available Audio Devices:")
    print("=" * 80)
    
    try:
        for i in range(p.get_device_count()):
            device_info = p.get_device_info_by_index(i)
            device_type = []
            if device_info['maxInputChannels'] > 0:
                device_type.append("INPUT")
            if device_info['maxOutputChannels'] > 0:
                device_type.append("OUTPUT")
            
            print(f"Device {i}: {device_info['name']}")
            print(f"  Type: {', '.join(device_type)}")
            print(f"  Sample Rate: {device_info['defaultSampleRate']} Hz")
            print(f"  Channels: {device_info['maxInputChannels']} in, {device_info['maxOutputChannels']} out")
            print()
        
        p.terminate()
        
    except Exception as e:
        print(f"❌ Error listing devices: {e}")


def list_available_devices():
    """Alias for list_audio_devices for backward compatibility."""
    return list_audio_devices()


def list_available_speakers():
    """List all available audio output devices (speakers)."""
    try:
        import pyaudio
        p = pyaudio.PyAudio()
    except ImportError:
        print("❌ PyAudio not available - cannot list speakers")
        return
    
    print("🔊 Available Audio Output Devices (Speakers):")
    print("=" * 80)
    
    try:
        for i in range(p.get_device_count()):
            device_info = p.get_device_info_by_index(i)
            if device_info['maxOutputChannels'] > 0:
                print(f"Device {i}: {device_info['name']}")
                print(f"  Sample Rate: {device_info['defaultSampleRate']} Hz")
                print(f"  Output Channels: {device_info['maxOutputChannels']}")
                print()
        
        p.terminate()
        
    except Exception as e:
        print(f"❌ Error listing speakers: {e}")


def find_blink500b2_device():
    """Find the Blink500B2+ device by name."""
    try:
        import pyaudio
    except ImportError:
        return None
    
    try:
        import pyaudio
        p = pyaudio.PyAudio()
        
        for i in range(p.get_device_count()):
            device_info = p.get_device_info_by_index(i)
            device_name = device_info['name']
            
            # Check if this is the Blink500B2+ device
            if "Blink500B2" in device_name or "blink500b2" in device_name.lower():
                print(f"🎤 Found Blink500B2+ device: {device_name} (index: {i})")
                p.terminate()
                return i
        
        p.terminate()
        return None
        
    except Exception as e:
        print(f"❌ Error finding Blink500B2+ device: {e}")
        return None

def test_blink500b2_device():
    """Test the Blink500B2+ device for recording capability."""
    try:
        import pyaudio
    except ImportError:
        print("❌ PyAudio not available - cannot test device")
        return False
    
    device_index = find_blink500b2_device()
    if device_index is None:
        print("❌ Blink500B2+ device not found")
        return False
    
    try:
        import pyaudio
        p = pyaudio.PyAudio()
        
        # Test if we can open the device
        try:
            stream = p.open(
                format=pyaudio.paFloat32,
                channels=1,
                rate=SAMPLE_RATE,
                input=True,
                input_device_index=device_index,
                frames_per_buffer=CHUNK_SIZE
            )
            stream.close()
            print(f"✅ Blink500B2+ device test successful (index: {device_index})")
            p.terminate()
            return True
            
        except Exception as e:
            print(f"❌ Blink500B2+ device test failed: {e}")
            p.terminate()
            return False
            
    except Exception as e:
        print(f"❌ Error testing Blink500B2+ device: {e}")
        return False

def find_default_input_device():
    """Find the default input device."""
    try:
        import pyaudio
    except ImportError:
        return None
    
    try:
        import pyaudio
        p = pyaudio.PyAudio()
        
        default_device = p.get_default_input_device_info()
        print(f"🎤 Default input device: {default_device['name']} (index: {default_device['index']})")
        
        p.terminate()
        return default_device['index']
        
    except Exception as e:
        print(f"❌ Error finding default input device: {e}")
        return None

def test_default_input_device():
    """Test the default input device for recording capability."""
    try:
        import pyaudio
    except ImportError:
        print("❌ PyAudio not available - cannot test device")
        return False
    
    device_index = find_default_input_device()
    if device_index is None:
        print("❌ Default input device not found")
        return False
    
    try:
        import pyaudio
        p = pyaudio.PyAudio()
        
        # Test if we can open the device
        try:
            stream = p.open(
                format=pyaudio.paFloat32,
                channels=1,
                rate=SAMPLE_RATE,
                input=True,
                input_device_index=device_index,
                frames_per_buffer=CHUNK_SIZE
            )
            stream.close()
            print(f"✅ Default input device test successful (index: {device_index})")
            p.terminate()
            return True
            
        except Exception as e:
            print(f"❌ Default input device test failed: {e}")
            p.terminate()
            return False
            
    except Exception as e:
        print(f"❌ Error testing default input device: {e}")
        return False

def find_blink500b2_by_pulseaudio_name():
    """Find Blink500B2+ device using PulseAudio device name."""
    try:
        import pyaudio
    except ImportError:
        return None
    
    try:
        import pyaudio
        p = pyaudio.PyAudio()
        
        for i in range(p.get_device_count()):
            device_info = p.get_device_info_by_index(i)
            device_name = device_info['name']
            
            # Check if this matches the PulseAudio device name
            if BLINK500B2_DEVICE_NAME in device_name:
                print(f"🎤 Found Blink500B2+ by PulseAudio name: {device_name} (index: {i})")
                
                # Test if we can open the device
                try:
                    stream = p.open(
                        format=pyaudio.paFloat32,
                        channels=1,
                        rate=SAMPLE_RATE,
                        input=True,
                        input_device_index=i,
                        frames_per_buffer=CHUNK_SIZE
                    )
                    stream.close()
                    print(f"✅ Blink500B2+ device test successful (index: {i})")
                    p.terminate()
                    return i
                    
                except Exception as e:
                    print(f"❌ Blink500B2+ device test failed: {e}")
                    continue
        
        p.terminate()
        return None
        
    except Exception as e:
        print(f"❌ Error finding Blink500B2+ by PulseAudio name: {e}")
        return None



# ============================================================================
# Ring Buffer Class
# ============================================================================

class RingBuffer:
    """Thread-safe ring buffer for audio data."""
    
    def __init__(self, size):
        self.size = size
        self.buffer = [0.0] * size
        self.head = 0
        self.count = 0
        self.lock = threading.Lock()
    
    def write(self, data):
        """Write data to the ring buffer. Ignores new data if buffer is full."""
        with self.lock:
            # If buffer is full, ignore new data
            if self.count >= self.size:
                return
            
            for sample in data:
                # Stop writing if buffer becomes full
                if self.count >= self.size:
                    break
                    
                self.buffer[self.head] = sample
                self.head = (self.head + 1) % self.size
                self.count += 1
    
    def read(self, size=None):
        """Read data from the ring buffer. If size is None, read all available data."""
        with self.lock:
            if self.count == 0:
                return []
            
            # If size is None, read all available data
            if size is None:
                read_size = self.count
            else:
                read_size = min(size, self.count)
            
            start = (self.head - self.count) % self.size
            
            if start + read_size <= self.size:
                # Single contiguous read
                result = self.buffer[start:start + read_size]
            else:
                # Wrap around read
                first_part = self.buffer[start:]
                second_part = self.buffer[:read_size - len(first_part)]
                result = first_part + second_part
            
            # Update count after reading
            self.count -= read_size
            return result
    
    def clear(self):
        """Clear the ring buffer."""
        with self.lock:
            self.head = 0
            self.count = 0
    
    def is_empty(self):
        """Check if the ring buffer is empty."""
        with self.lock:
            return self.count == 0
    
    def is_full(self):
        """Check if the ring buffer is full."""
        with self.lock:
            return self.count == self.size
    
    def get_count(self):
        """Get the current count of items in the buffer."""
        with self.lock:
            return self.count


# ============================================================================
# Audio Player Classes
# ============================================================================

class AudioPlayer:
    """Unified audio player that uses RingBuffer internally for seamless playback with callback mode."""
    
    def __init__(self, buffer_size_seconds=180):
        """
        Initialize the AudioPlayer with internal ring buffer and thread-based playback.
        
        Args:
            buffer_size_seconds (int): Size of the internal ring buffer in seconds
        """
        # Initialize internal ring buffer
        self.ring_buffer = RingBuffer(size=SAMPLE_RATE * buffer_size_seconds)
        
        # Initialize PyAudio
        self.p = pyaudio.PyAudio()
        self.logger = get_class_logger('AudioPlayer')
        self.logger.info(f"🔊 AudioPlayer initialized with {buffer_size_seconds}s buffer (thread mode)")
        
        # Thread-based playback state
        self.stream = None
        self.device_sample_rate = None
        self.is_stream_active = False
        
        # Intermediate buffer for consistent playback
        self.intermediate_buffer_size = 1024  # Fixed size buffer
        self.intermediate_buffer = []
        self.intermediate_buffer_lock = threading.Lock()
        
        # Buffer filling thread
        self.buffer_thread = None
        self.buffer_thread_stop = threading.Event()
        
        # Audio playback thread
        self.playback_thread = None
        self.playback_thread_stop = threading.Event()
        
        # Initialize audio stream (no callback)
        self._init_audio_stream()
    
    def _buffer_filling_worker(self):
        """Worker thread that continuously fills the intermediate buffer from the ring buffer."""
        self.logger.info("🔊 Buffer filling thread started")
        
        while not self.buffer_thread_stop.is_set():
            try:
                with self.intermediate_buffer_lock:
                    current_size = len(self.intermediate_buffer)
                
                # Only fill if intermediate buffer has space
                if current_size < self.intermediate_buffer_size:
                    # Calculate how many samples to read
                    samples_needed = self.intermediate_buffer_size - current_size
                    
                    # Read from ring buffer
                    new_data = self.ring_buffer.read(samples_needed)
                    
                    if new_data:
                        with self.intermediate_buffer_lock:
                            self.intermediate_buffer.extend(new_data)
                            # Log buffer status occasionally
                            if len(self.intermediate_buffer) % 1000 == 0:
                                self.logger.info(f"🔊 Intermediate buffer: {len(self.intermediate_buffer)}/{self.intermediate_buffer_size} samples")
                
                # Small sleep to prevent busy waiting
                self.buffer_thread_stop.wait(0.001)
                
            except Exception as e:
                self.logger.error(f"❌ Buffer filling thread error: {e}")
                self.buffer_thread_stop.wait(0.01)  # Wait longer on error
        
        self.logger.info("🔊 Buffer filling thread stopped")
    
    def _playback_worker(self):
        """Worker thread that continuously plays audio from the intermediate buffer."""
        self.logger.info("🔊 Playback thread started")
        
        while not self.playback_thread_stop.is_set():
            try:
                with self.intermediate_buffer_lock:
                    buffer_size = len(self.intermediate_buffer)
                
                # Play if intermediate buffer has data available
                if buffer_size > 0:
                    # Copy the entire intermediate buffer
                    with self.intermediate_buffer_lock:
                        if self.intermediate_buffer:
                            # Copy the whole buffer
                            audio_data = self.intermediate_buffer.copy()
                            # Clear the intermediate buffer after copying
                            self.intermediate_buffer.clear()
                        else:
                            audio_data = []
                    
                    if audio_data and len(audio_data) > 0:
                        # Convert to numpy array
                        audio_array = np.array(audio_data, dtype=np.float32)
                        
                        # Resample audio if needed (from 16kHz to device's native rate)
                        if hasattr(self, 'device_sample_rate') and self.device_sample_rate != SAMPLE_RATE:
                            audio_array = resample_audio(audio_array, SAMPLE_RATE, self.device_sample_rate)
                        
                        # Apply volume control
                        audio_array = audio_array * OUTPUT_VOLUME
                        
                        # Convert to 16-bit integer format
                        audio_int16 = (audio_array * 32767).astype(np.int16)
                        
                        # Play audio using stream.write
                        if self.stream and self.stream.is_active():
                            try:
                                self.stream.write(audio_int16.tobytes())
                                
                                # Log playback activity (but limit frequency to avoid spam)
                                if not hasattr(self, '_playback_count'):
                                    self._playback_count = 0
                                self._playback_count += 1
                                
                                if self._playback_count % 100 == 0:  # Log every 100th playback
                                    self.logger.info(f"🔊 Playback: played entire buffer ({len(audio_data)} samples), intermediate buffer now empty")
                                    
                            except Exception as write_error:
                                self.logger.warning(f"⚠️ Audio write error: {write_error}")
                        else:
                            self.logger.warning("⚠️ Audio stream is not active, skipping playback")
                
                # Small sleep to prevent busy waiting
                self.playback_thread_stop.wait(0.001)
                
            except Exception as e:
                self.logger.error(f"❌ Playback thread error: {e}")
                self.playback_thread_stop.wait(0.01)  # Wait longer on error
        
        self.logger.info("🔊 Playback thread stopped")
    
    def _init_audio_stream(self):
        """Initialize the audio stream using only OUTPUT_DEVICE_NAME."""
        if not OUTPUT_DEVICE_NAME:
            self.logger.fatal("❌ FATAL: OUTPUT_DEVICE_NAME is not configured")
            raise RuntimeError("OUTPUT_DEVICE_NAME must be configured")
        
        device_found = False
        
        try:
            # Handle PyAudio device names (exact match)
            self.logger.info(f"🔊 Looking for PyAudio device: {OUTPUT_DEVICE_NAME}")
            
            # List all available devices for debugging
            self.logger.info("🔊 Available PyAudio devices:")
            for i in range(self.p.get_device_count()):
                device_info = self.p.get_device_info_by_index(i)
                device_name = device_info['name']
                if device_info['maxOutputChannels'] > 0:  # Only output devices
                    self.logger.info(f"  Device {i}: {device_name}")
            
            # Find exact device name match
            for i in range(self.p.get_device_count()):
                device_info = self.p.get_device_info_by_index(i)
                if device_info['name'] == OUTPUT_DEVICE_NAME:
                    # Use device's native sample rate
                    self.device_sample_rate = int(device_info['defaultSampleRate'])
                    self.stream = self.p.open(
                        format=pyaudio.paInt16,
                        channels=1,
                        rate=self.device_sample_rate,
                        output=True,
                        output_device_index=i,
                        frames_per_buffer=CHUNK_SIZE  # Set buffer size
                    )
                    self.logger.info(f"🔊 Using configured PyAudio device: {device_info['name']} (index: {i}) at {self.device_sample_rate}Hz")
                    device_found = True
                    break
            
            if not device_found:
                self.logger.fatal(f"❌ FATAL: PyAudio device '{OUTPUT_DEVICE_NAME}' not found in PyAudio devices")
                raise RuntimeError(f"PyAudio device '{OUTPUT_DEVICE_NAME}' not found")
                
        except Exception as e:
            self.logger.fatal(f"❌ FATAL: Failed to initialize audio stream with device '{OUTPUT_DEVICE_NAME}': {e}")
            raise RuntimeError(f"Failed to initialize audio stream: {e}")
        
        if not device_found:
            self.logger.fatal(f"❌ FATAL: No audio device found matching '{OUTPUT_DEVICE_NAME}'")
            raise RuntimeError(f"No audio device found matching '{OUTPUT_DEVICE_NAME}'")

    def start(self):
        """Start the audio stream and threads (thread mode)."""
        if self.stream and not self.is_stream_active:
            # Start buffer filling thread
            if self.buffer_thread is None or not self.buffer_thread.is_alive():
                self.buffer_thread_stop.clear()
                self.buffer_thread = threading.Thread(target=self._buffer_filling_worker, daemon=True)
                self.buffer_thread.start()
                self.logger.info("🔊 Buffer filling thread started")
            
            # Start playback thread
            if self.playback_thread is None or not self.playback_thread.is_alive():
                self.playback_thread_stop.clear()
                self.playback_thread = threading.Thread(target=self._playback_worker, daemon=True)
                self.playback_thread.start()
                self.logger.info("🔊 Playback thread started")
            
            # Start audio stream
            self.stream.start_stream()
            self.is_stream_active = True
            self.logger.info("🔊 AudioPlayer stream started (thread mode)")
    
    def stop(self):
        """Stop the audio stream and all threads."""
        if self.stream and self.is_stream_active:
            self.stream.stop_stream()
            self.is_stream_active = False
            self.logger.info("🔊 AudioPlayer stream stopped")
        
        # Stop playback thread
        if self.playback_thread and self.playback_thread.is_alive():
            self.playback_thread_stop.set()
            self.playback_thread.join(timeout=2.0)
            self.playback_thread = None
            self.logger.info("🔊 Playback thread stopped")
        
        # Stop buffer filling thread
        if self.buffer_thread and self.buffer_thread.is_alive():
            self.buffer_thread_stop.set()
            self.buffer_thread.join(timeout=2.0)
            self.buffer_thread = None
            self.logger.info("🔊 Buffer filling thread stopped")
    
    
    
    def play_audio(self, audio_data):
        """
        Play audio data. This is the main user interface method.
        
        Args:
            audio_data (list): List of audio samples to play
        """
        self.logger.info(f"play_audio called with {len(audio_data)} samples")
        
        # Start the stream if not already running
        if not self.is_stream_active:
            self.start()
        
        # Write audio data to the ring buffer (callback will handle playback)
        self.ring_buffer.write(audio_data)
    
    def write_audio(self, audio_data):
        """
        Write audio data to the buffer (alias for play_audio for compatibility).
        
        Args:
            audio_data (list): List of audio samples to play
        """
        self.play_audio(audio_data)
    
    def clear_buffer(self):
        """Clear the audio buffers."""
        self.ring_buffer.clear()
        with self.intermediate_buffer_lock:
            self.intermediate_buffer.clear()
        self.logger.info("🔊 Audio buffers cleared")
    
    def is_playing(self):
        """Check if audio is currently playing (stream is active and buffers have data)."""
        with self.intermediate_buffer_lock:
            intermediate_has_data = len(self.intermediate_buffer) > 0
        ring_has_data = not self.ring_buffer.is_empty()
        return self.is_stream_active and (intermediate_has_data or ring_has_data)
    
    def set_volume(self, volume):
        """
        Set the output volume.
        
        Args:
            volume (float): Volume level (0.0 = 0%, 1.0 = 100%, 2.0 = 200%)
        """
        global OUTPUT_VOLUME
        OUTPUT_VOLUME = max(0.0, min(volume, 2.0))  # Clamp between 0% and 200%
        self.logger.info(f"🔊 Volume set to: {OUTPUT_VOLUME*100:.0f}%")
    
    def get_volume(self):
        """Get the current output volume."""
        return OUTPUT_VOLUME
    
    def close(self):
        """Close the audio player and clean up resources."""
        self.stop()
        if self.stream:
            self.stream.close()
            self.stream = None
        if self.p:
            self.p.terminate()
            self.p = None
        self.logger.info("🔊 AudioPlayer closed")
