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

def get_class_logger(class_name):
    """Get a dedicated logger for a specific class."""
    # Create logs directory if it doesn't exist
    os.makedirs('./logs', exist_ok=True)
    
    # Create class-specific log file (single file per class)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    log_filename = f'./logs/{class_name}_{timestamp}.log'
    
    # Create logger
    logger = logging.getLogger(class_name)
    logger.setLevel(logging.INFO)
    
    return logger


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
        """Write data to the ring buffer."""
        with self.lock:
            for sample in data:
                self.buffer[self.head] = sample
                self.head = (self.head + 1) % self.size
                if self.count < self.size:
                    self.count += 1
    
    def read(self, size):
        """Read data from the ring buffer."""
        with self.lock:
            if self.count == 0:
                return []
            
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
    """Unified audio player that uses RingBuffer internally for seamless playback."""
    
    def __init__(self, buffer_size_seconds=180):
        """
        Initialize the AudioPlayer with internal ring buffer.
        
        Args:
            buffer_size_seconds (int): Size of the internal ring buffer in seconds
        """
        self.thread = None
        self.thread_stop = threading.Event()
        
        # Initialize internal ring buffer
        self.ring_buffer = RingBuffer(size=SAMPLE_RATE * buffer_size_seconds)
        
        # Initialize PyAudio
        self.p = pyaudio.PyAudio()
        self.logger = logging.getLogger('AudioPlayer')
        self.logger.info(f"🔊 AudioPlayer initialized with {buffer_size_seconds}s buffer")
        
        # Initialize audio stream
        self._init_audio_stream()
    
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
        """Start the audio playback thread."""
        if self.thread is None or not self.thread.is_alive():
            self.thread_stop.clear()
            self.thread = threading.Thread(target=self._worker, daemon=True)
            self.thread.start()
            self.logger.info("🔊 AudioPlayer thread started")
    
    def stop(self):
        """Stop the audio playback thread."""
        if self.thread is not None and self.thread.is_alive():
            self.thread_stop.set()
            self.thread.join(timeout=5.0)
            self.thread = None
            self.logger.info("🔊 AudioPlayer thread stopped")
    
    def _worker(self):
        """Ring buffer-based audio playback worker."""
        while not self.thread_stop.is_set():
            if not self.ring_buffer.is_empty():
                # Read a chunk from the ring buffer
                buffer_data = self.ring_buffer.read(CHUNK_SIZE)
                if buffer_data:
                    self.logger.info(f"🔊 Playing {len(buffer_data)} samples, remaining: {self.ring_buffer.get_count()}/{self.ring_buffer.size}")

                    self._play_audio_chunk(buffer_data)
            else:
                # Sleep briefly if buffer is empty
                self.thread_stop.wait(0.01)
    
    def _play_audio_chunk(self, audio_data):
        """Play a chunk of audio data."""
        self.logger.info(f"🔊 Playing {len(audio_data)} samples")
        try:
            audio_array = np.array(audio_data, dtype=np.float32)
            
            # Resample audio if needed (from 16kHz to device's native rate)
            if hasattr(self, 'device_sample_rate') and self.device_sample_rate != SAMPLE_RATE:
                audio_array = resample_audio(audio_array, SAMPLE_RATE, self.device_sample_rate)
                self.logger.info(f"🔊 Resampled audio from {SAMPLE_RATE}Hz to {self.device_sample_rate}Hz")
            
            # Apply volume control
            audio_array = audio_array * OUTPUT_VOLUME
            if OUTPUT_VOLUME != 1.0:
                self.logger.info(f"🔊 Applied volume: {OUTPUT_VOLUME*100:.0f}%")
            
            # Convert to 16-bit integer format
            audio_int16 = (audio_array * 32767).astype(np.int16)

            # Play audio with timeout to prevent hanging
            if self.stream and self.stream.is_active():
                try:
                    self.stream.write(audio_int16.tobytes())
                except Exception as write_error:
                    self.logger.warning(f"⚠️ Audio write error: {write_error}")
                    # Try to recover by stopping and restarting the stream
                    try:
                        self.stream.stop_stream()
                        self.stream.close()
                        self._init_audio_stream()
                    except Exception as recovery_error:
                        self.logger.error(f"❌ Failed to recover audio stream: {recovery_error}")
            else:
                self.logger.warning("⚠️ Audio stream is not active, skipping playback")
                
            self.logger.info(f"🔊 Played {len(audio_data)} samples")
        except Exception as e:
            self.logger.error(f"⚠️ Error playing audio: {e}")
    
    def play_audio(self, audio_data):
        """
        Play audio data. This is the main user interface method.
        
        Args:
            audio_data (list): List of audio samples to play
        """
        self.logger.info(f"play_audio called with {len(audio_data)} samples")
        
        # Start the playback thread if not already running
        if self.thread is None or not self.thread.is_alive():
            self.start()
        
        # Write audio data to the ring buffer
        self.ring_buffer.write(audio_data)
    
    def write_audio(self, audio_data):
        """
        Write audio data to the buffer (alias for play_audio for compatibility).
        
        Args:
            audio_data (list): List of audio samples to play
        """
        self.play_audio(audio_data)
    
    def clear_buffer(self):
        """Clear the audio buffer."""
        self.ring_buffer.clear()
        self.logger.info("🔊 Audio buffer cleared")
    
    def is_playing(self):
        """Check if audio is currently playing (buffer has data)."""
        return not self.ring_buffer.is_empty()
    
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
        if hasattr(self, 'stream') and self.stream:
            self.stream.close()
        if hasattr(self, 'p') and self.p:
            self.p.terminate()
        self.logger.info("🔊 AudioPlayer closed")
