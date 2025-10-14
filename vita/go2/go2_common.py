#!/usr/bin/env python3
"""
VITA Go2 Common Functions - Shared utilities for Go2 client applications

This module contains common functions, constants, and utilities for the
Go2 voice control application.
"""

import socketio
import time
import numpy as np
import os
import threading
import wave
import logging
from datetime import datetime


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
    log_filename = f'./logs/{class_name}.log'
    
    # Create logger for this class
    logger = logging.getLogger(class_name)
    
    # Add file handler if not already added
    if not any(isinstance(h, logging.FileHandler) for h in logger.handlers):
        file_handler = logging.FileHandler(log_filename)
        file_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
        logger.addHandler(file_handler)
        logger.setLevel(logging.INFO)
        # Prevent duplicate logs to console
        logger.propagate = False
    
    return logger


# ============================================================================
# Audio Library Imports and Availability Checks
# ============================================================================

# Audio playback
try:
    import simpleaudio as sa
    AUDIO_PLAYBACK_AVAILABLE = True
except ImportError:
    sa = None
    AUDIO_PLAYBACK_AVAILABLE = False
    print("⚠️  Warning: simpleaudio not installed. Audio playback disabled.")

# Audio recording
try:
    import pyaudio
    AUDIO_RECORDING_AVAILABLE = True
except ImportError:
    AUDIO_RECORDING_AVAILABLE = False
    print("⚠️  Warning: pyaudio not installed. Microphone recording disabled.")

# Audio resampling
try:
    from scipy import signal
    AUDIO_RESAMPLING_AVAILABLE = True
except ImportError:
    try:
        import librosa
        AUDIO_RESAMPLING_AVAILABLE = True
        RESAMPLING_METHOD = 'librosa'
    except ImportError:
        AUDIO_RESAMPLING_AVAILABLE = False
        print("⚠️  Warning: scipy or librosa not installed. Audio resampling disabled.")

# ============================================================================
# Constants
# ============================================================================

# Audio constants
SAMPLE_RATE = 16000
CHUNK_DURATION = 0.4  # seconds
CHUNK_SIZE = int(SAMPLE_RATE * CHUNK_DURATION)
INPUT_GAIN = 0.5  # Input gain multiplier (0.5 = 50% of original level)

# Device selection
INPUT_DEVICE_INDEX = None  # None = use default device, 'blink500b2' = use Blink500B2+
BLINK500B2_DEVICE_NAME = "alsa_input.usb-Shenzhen_jiayz_photo_industrial_ltd_Blink500B2__XSP123456781001585002101FFFFFFfg-01.iec958-stereo"

# Audio output device selection
OUTPUT_DEVICE_INDEX = None  # None = use default device, 'nomachine' = use NoMachine audio
NOMACHINE_DEVICE_NAME = "alsa_output.usb-Shenzhen_jiayz_photo_industrial_ltd_Blink500B2__XSP123456781001585002101FFFFFFfg-01.iec958-stereo"

# Recording settings
RECORDING_SAVE_ENABLED = False
RECORDING_SAVE_INTERVAL = 20  # seconds

# ============================================================================
# Global Data Structures
# ============================================================================

# Create SocketIO client
# ============================================================================
# Legacy Global Variables (for backward compatibility)
# ============================================================================

# Note: Legacy global variables and event handlers have been removed
# as they are no longer used. The VITASocketIOClient class handles
# all Socket.IO functionality.

# ============================================================================
# Audio Processing Functions
# ============================================================================

def resample_audio(audio_data, original_rate, target_rate):
    """Resample audio data from original_rate to target_rate."""
    if not AUDIO_RESAMPLING_AVAILABLE:
        print("⚠️  Audio resampling not available, returning original data")
        return audio_data
    
    if original_rate == target_rate:
        return audio_data
    
    try:
        if 'RESAMPLING_METHOD' in globals() and RESAMPLING_METHOD == 'librosa':
            import librosa
            resampled = librosa.resample(audio_data, orig_sr=original_rate, target_sr=target_rate)
        else:
            from scipy import signal
            # Calculate resampling ratio
            ratio = target_rate / original_rate
            # Resample using scipy
            resampled = signal.resample(audio_data, int(len(audio_data) * ratio))
        
        return resampled
    except Exception as e:
        print(f"⚠️  Error resampling audio: {e}")
        return audio_data

# ============================================================================
# File I/O Functions (removed - unused in main application)
# ============================================================================

# Note: File I/O functions have been removed as they are not used
# in the main application. They were only used by the test suite.

# ============================================================================
# Audio Device Functions
# ============================================================================

def list_available_devices():
    """List all available audio input devices."""
    try:
        import pyaudio
        p = pyaudio.PyAudio()
        
        print("🎤 Available Audio Input Devices:")
        print("=" * 50)
        
        input_devices = []
        for i in range(p.get_device_count()):
            info = p.get_device_info_by_index(i)
            if info['maxInputChannels'] > 0:
                input_devices.append((i, info))
                print(f"  Device {i}: {info['name']}")
                print(f"    Channels: {info['maxInputChannels']}, Rate: {info['defaultSampleRate']}")
        
        if not input_devices:
            print("❌ No input devices found!")
            p.terminate()
            return []
        
        p.terminate()
        return input_devices
        
    except Exception as e:
        print(f"❌ Error listing devices: {e}")
        return []

def list_available_speakers():
    """List all available audio output devices (speakers)."""
    try:
        import pyaudio
        p = pyaudio.PyAudio()
        
        print("🔊 Available Audio Output Devices (Speakers):")
        print("=" * 50)
        
        output_devices = []
        for i in range(p.get_device_count()):
            info = p.get_device_info_by_index(i)
            if info['maxOutputChannels'] > 0:
                output_devices.append((i, info))
                print(f"  Device {i}: {info['name']}")
                print(f"    Channels: {info['maxOutputChannels']}, Rate: {info['defaultSampleRate']}")
        
        if not output_devices:
            print("❌ No output devices found!")
            p.terminate()
            return []
        
        p.terminate()
        return output_devices
        
    except Exception as e:
        print(f"❌ Error listing speakers: {e}")
        return []

def find_and_test_blink500b2_device():
    """Find and test the Blink500B2+ device. Exit if cannot open."""
    try:
        import pyaudio
        p = pyaudio.PyAudio()
        
        print("🔍 Searching for Blink500B2+ device...")
        
        # First, try to find a device with Blink500B2+ in the name
        for i in range(p.get_device_count()):
            info = p.get_device_info_by_index(i)
            if info['maxInputChannels'] > 0:
                # Check if this device matches our Blink500B2+ device
                if ('blink' in info['name'].lower() or 
                    'usb' in info['name'].lower() or
                    'shenzhen' in info['name'].lower()):
                    print(f"✅ Found Blink500B2+ device: {info['name']} (Index: {i})")
                    print(f"   Default sample rate: {info['defaultSampleRate']}")
                    
                    # Use device's native sample rate (48kHz for Blink500B2+)
                    device_sample_rate = int(info['defaultSampleRate'])
                    try:
                        test_stream = p.open(
                            format=pyaudio.paFloat32,
                            channels=1,
                            rate=device_sample_rate,
                            input=True,
                            input_device_index=i,
                            frames_per_buffer=1024
                        )
                        test_stream.close()
                        print(f"✅ Successfully tested Blink500B2+ device (Index: {i}) at {device_sample_rate}Hz (native)")
                        p.terminate()
                        return i, device_sample_rate
                    except Exception as e:
                        print(f"❌ Cannot open Blink500B2+ device (Index: {i}) at {device_sample_rate}Hz: {e}")
                        # Try with 44100Hz as fallback
                        try:
                            test_stream = p.open(
                                format=pyaudio.paFloat32,
                                channels=1,
                                rate=44100,
                                input=True,
                                input_device_index=i,
                                frames_per_buffer=1024
                            )
                            test_stream.close()
                            print(f"✅ Successfully tested Blink500B2+ device (Index: {i}) at 44100Hz (fallback)")
                            p.terminate()
                            return i, 44100
                        except Exception as e2:
                            print(f"❌ Cannot open Blink500B2+ device (Index: {i}) at 44100Hz: {e2}")
                            p.terminate()
                            return None, None
        
        # If not found by name, check if Blink500B2+ is set as default in PulseAudio
        try:
            default_info = p.get_default_input_device_info()
            print(f"🔍 Checking default device: {default_info['name']} (Index: {default_info['index']})")
            print(f"   Default sample rate: {default_info['defaultSampleRate']}")
            
            # Use device's native sample rate
            device_sample_rate = int(default_info['defaultSampleRate'])
            try:
                test_stream = p.open(
                    format=pyaudio.paFloat32,
                    channels=1,
                    rate=device_sample_rate,
                    input=True,
                    input_device_index=default_info['index'],
                    frames_per_buffer=1024
                )
                test_stream.close()
                print(f"✅ Successfully tested default device (Blink500B2+): {default_info['name']} (Index: {default_info['index']}) at {device_sample_rate}Hz (native)")
                p.terminate()
                return default_info['index'], device_sample_rate
            except Exception as e:
                print(f"❌ Cannot open default device (Index: {default_info['index']}) at {device_sample_rate}Hz: {e}")
                # Try with 44100Hz as fallback
                try:
                    test_stream = p.open(
                        format=pyaudio.paFloat32,
                        channels=1,
                        rate=44100,
                        input=True,
                        input_device_index=default_info['index'],
                        frames_per_buffer=1024
                    )
                    test_stream.close()
                    print(f"✅ Successfully tested default device (Index: {default_info['index']}) at 44100Hz (fallback)")
                    p.terminate()
                    return default_info['index'], 44100
                except Exception as e2:
                    print(f"❌ Cannot open default device (Index: {default_info['index']}) at 44100Hz: {e2}")
                    p.terminate()
                    return None, None
        except Exception as e:
            print(f"❌ Error getting default device: {e}")
            p.terminate()
            return None, None
        
    except Exception as e:
        print(f"❌ Error finding Blink500B2+ device: {e}")
        return None, None

def find_and_test_nomachine_device():
    """Find and test the NoMachine audio output device."""
    try:
        import pyaudio
        p = pyaudio.PyAudio()
        
        print("🔍 Searching for NoMachine audio output device...")
        
        # First, try to find a device with NoMachine in the name
        for i in range(p.get_device_count()):
            info = p.get_device_info_by_index(i)
            if info['maxOutputChannels'] > 0:
                # Check if this device matches NoMachine audio
                if ('nomachine' in info['name'].lower() or 
                    'nx' in info['name'].lower() or
                    'blink' in info['name'].lower() or
                    'shenzhen' in info['name'].lower()):
                    print(f"✅ Found NoMachine audio device: {info['name']} (Index: {i})")
                    print(f"   Default sample rate: {info['defaultSampleRate']}")
                    
                    # Use device's native sample rate
                    device_sample_rate = int(info['defaultSampleRate'])
                    try:
                        test_stream = p.open(
                            format=pyaudio.paFloat32,
                            channels=1,
                            rate=device_sample_rate,
                            output=True,
                            output_device_index=i,
                            frames_per_buffer=1024
                        )
                        test_stream.close()
                        print(f"✅ Successfully tested NoMachine audio device (Index: {i}) at {device_sample_rate}Hz (native)")
                        p.terminate()
                        return i, device_sample_rate
                    except Exception as e:
                        print(f"❌ Cannot open NoMachine audio device (Index: {i}) at {device_sample_rate}Hz: {e}")
                        # Try with 44100Hz as fallback
                        try:
                            test_stream = p.open(
                                format=pyaudio.paFloat32,
                                channels=1,
                                rate=44100,
                                output=True,
                                output_device_index=i,
                                frames_per_buffer=1024
                            )
                            test_stream.close()
                            print(f"✅ Successfully tested NoMachine audio device (Index: {i}) at 44100Hz (fallback)")
                            p.terminate()
                            return i, 44100
                        except Exception as e2:
                            print(f"❌ Cannot open NoMachine audio device (Index: {i}) at 44100Hz: {e2}")
                            p.terminate()
                            return None, None
        
        # If not found by name, check if NoMachine is set as default in PulseAudio
        try:
            default_info = p.get_default_output_device_info()
            print(f"🔍 Checking default output device: {default_info['name']} (Index: {default_info['index']})")
            print(f"   Default sample rate: {default_info['defaultSampleRate']}")
            
            # Use device's native sample rate
            device_sample_rate = int(default_info['defaultSampleRate'])
            try:
                test_stream = p.open(
                    format=pyaudio.paFloat32,
                    channels=1,
                    rate=device_sample_rate,
                    output=True,
                    output_device_index=default_info['index'],
                    frames_per_buffer=1024
                )
                test_stream.close()
                print(f"✅ Successfully tested default output device (NoMachine): {default_info['name']} (Index: {default_info['index']}) at {device_sample_rate}Hz (native)")
                p.terminate()
                return default_info['index'], device_sample_rate
            except Exception as e:
                print(f"❌ Cannot open default output device (Index: {default_info['index']}) at {device_sample_rate}Hz: {e}")
                # Try with 44100Hz as fallback
                try:
                    test_stream = p.open(
                        format=pyaudio.paFloat32,
                        channels=1,
                        rate=44100,
                        output=True,
                        output_device_index=default_info['index'],
                        frames_per_buffer=1024
                    )
                    test_stream.close()
                    print(f"✅ Successfully tested default output device (Index: {default_info['index']}) at 44100Hz (fallback)")
                    p.terminate()
                    return default_info['index'], 44100
                except Exception as e2:
                    print(f"❌ Cannot open default output device (Index: {default_info['index']}) at 44100Hz: {e2}")
                    p.terminate()
                    return None, None
        except Exception as e:
            print(f"❌ Error getting default output device: {e}")
            p.terminate()
            return None, None
        
    except Exception as e:
        print(f"❌ Error finding NoMachine audio device: {e}")
        return None, None

# ============================================================================
# Ring Buffer Class
# ============================================================================

class RingBuffer:
    """Thread-safe ring buffer for audio data."""
    
    def __init__(self, size):
        self.size = size
        self.buffer = [0.0] * size
        self.write_pos = 0
        self.read_pos = 0
        self.count = 0
        self.lock = threading.Lock()
    
    def write(self, data):
        """Write data to ring buffer (thread-safe). Returns False if buffer was full."""
        with self.lock:
            buffer_was_full = False
            
            for sample in data:
                self.buffer[self.write_pos] = sample
                self.write_pos = (self.write_pos + 1) % self.size
                
                # Update count (don't exceed buffer size)
                if self.count < self.size:
                    self.count += 1
                else:
                    # Buffer is full, advance read position (overwrite oldest data)
                    self.read_pos = (self.read_pos + 1) % self.size
                    buffer_was_full = True
            
            return buffer_was_full
    
    def read_all(self):
        """Read all available data from ring buffer (thread-safe)."""
        with self.lock:
            if self.count == 0:
                return []
            
            # Read all available data
            data = []
            for _ in range(self.count):
                data.append(self.buffer[self.read_pos])
                self.read_pos = (self.read_pos + 1) % self.size
            
            # Reset count and positions
            self.count = 0
            self.read_pos = self.write_pos
            
            return data
    
    def get_count(self):
        """Get number of elements in buffer (thread-safe)."""
        with self.lock:
            return self.count
    
    def is_empty(self):
        """Check if buffer is empty (thread-safe)."""
        with self.lock:
            return self.count == 0
    
    def is_full(self):
        """Check if buffer is full (thread-safe)."""
        with self.lock:
            return self.count == self.size

# ============================================================================
# Audio Player Classes
# ============================================================================

class AudioPlayer:
    """Base class for audio playback functionality."""
    
    def __init__(self):
        self.thread = None
        self.thread_stop = threading.Event()
    
    def start(self):
        """Start the audio playback thread."""
        if self.thread is None or not self.thread.is_alive():
            self.thread_stop.clear()
            self.thread = threading.Thread(target=self._worker, daemon=True)
            self.thread.start()
    
    def stop(self):
        """Stop the audio playback thread."""
        if self.thread is not None and self.thread.is_alive():
            self.thread_stop.set()
            self.thread.join(timeout=2.0)
            self.thread = None
    
    def _worker(self):
        """Worker method to be implemented by subclasses."""
        raise NotImplementedError("Subclasses must implement _worker method")
    
    def _play_audio(self, audio_data):
        """Play audio data using simpleaudio with optional output device selection."""
        if not AUDIO_PLAYBACK_AVAILABLE or len(audio_data) == 0:
            return
        
        try:
            audio_array = np.array(audio_data, dtype=np.float32)
            audio_int16 = (audio_array * 32767).astype(np.int16)
            
            # Use simpleaudio for playback (it doesn't support device selection directly)
            # For device-specific playback, we would need to use pyaudio instead
            play_obj = sa.play_buffer(
                audio_int16.tobytes(),
                num_channels=1,
                bytes_per_sample=2,
                sample_rate=SAMPLE_RATE
            )
            
            # Track current playback object
            self.current_play_obj = play_obj
            
            # Wait for audio to finish, but check for thread stop signal periodically
            while play_obj.is_playing() and not self.thread_stop.is_set():
                time.sleep(0.1)  # Check every 100ms
            
            # If thread is stopping, stop the audio playback
            if self.thread_stop.is_set():
                play_obj.stop()
                self.logger.info("🛑 Audio playback interrupted due to thread stop")
            else:
                play_obj.wait_done()  # Ensure audio finishes completely
            
            # Clear current playback object when done
            self.current_play_obj = None
                
        except Exception as e:
            self.logger.error(f"⚠️ Error playing audio: {e}")
            self.current_play_obj = None


class RingBufferAudioPlayer(AudioPlayer):
    """Audio player using ring buffer approach (for continuous mode)."""
    
    def __init__(self, buffer_size_seconds=30, output_device_index=None):
        super().__init__()
        self.ring_buffer = RingBuffer(size=SAMPLE_RATE * buffer_size_seconds)
        self.logger = get_class_logger('RingBufferAudioPlayer')
        self.current_play_obj = None  # Track current audio playback
        self.output_device_index = output_device_index  # Specific output device to use
    
    def _worker(self):
        """Ring buffer-based audio playback worker."""
        self.logger.info("🎵 Audio playback thread started (ring buffer mode)")
        
        try:
            while not self.thread_stop.is_set():
                try:
                    # Read all available data from ring buffer (thread-safe)
                    buffer_data = self.ring_buffer.read_all()
                    
                    if len(buffer_data) > 0:
                        self.logger.info(f"🔊 Playing {len(buffer_data)} samples from ring buffer")
                        self._play_audio(buffer_data)
                        self.logger.info(f"🔊 Played {len(buffer_data)} samples from ring buffer (remaining: {self.ring_buffer.get_count()}/{self.ring_buffer.size})")
                    
                except Exception as e:
                    self.logger.error(f"⚠️ Error in audio playback thread: {e}")
                    
        except Exception as e:
            self.logger.error(f"❌ Error initializing audio playback thread: {e}")
        finally:
            self.logger.info("🎵 Audio playback thread stopped (ring buffer mode)")
    
    def write_audio(self, audio_data):
        """Write audio data to the ring buffer."""
        self.ring_buffer.write(audio_data)
    
    def is_empty(self):
        """Check if the ring buffer is empty."""
        return self.ring_buffer.is_empty()
    
    def is_running(self):
        """Check if the audio playback thread is running."""
        return self.thread is not None and self.thread.is_alive()
    
    def is_playing_audio(self):
        """Check if audio is currently being played."""
        return (self.current_play_obj is not None and 
                hasattr(self.current_play_obj, 'is_playing') and 
                self.current_play_obj.is_playing())
    
    def stop(self):
        """Stop the audio playback thread and ensure clean shutdown."""
        if self.is_running():
            self.logger.info("🛑 Stopping ring buffer audio player...")
            
            # First, signal the thread to stop
            self.thread_stop.set()
            
            # Wait for thread to finish gracefully, with longer timeout for audio completion
            self.thread.join(timeout=10.0)  # Give more time for audio to finish playing
            
            if self.thread.is_alive():
                self.logger.warning("⚠️ Audio thread did not stop gracefully, forcing termination")
                # Force terminate if still alive after timeout
                self.thread.join(timeout=1.0)
            else:
                self.logger.info("✅ Audio thread stopped successfully")
            self.thread = None
        else:
            self.logger.info("ℹ️ Audio player was not running")

# ============================================================================
# SocketIO Client Class
# ============================================================================

class VITASocketIOClient:
    """SocketIO client for VITA server communication."""
    
    def __init__(self):
        self.sio = socketio.Client()
        self.connection_lost = False
        self.received_data = {
            'text_chunks': [],
            'complete_text': '',
            'audio_chunks': [],
            'complete_audio': [],
            'tool_results': []
        }
        self.last_data_time = {'timestamp': time.time()}
        self.audio_stream_count = 0
        self.audio_player = None  # Will be set by the application
        self.audio_recorder = None  # Will be set by the application
        self.logger = get_class_logger('VITASocketIOClient')
        self._setup_event_handlers()
    
    def set_audio_player(self, audio_player):
        """Set the audio player for playing received audio responses."""
        self.audio_player = audio_player
        self.logger.info("🔊 Audio player connected to SocketIO client")
    
    def set_audio_recorder(self, audio_recorder):
        """Set the audio recorder for recording audio input."""
        self.audio_recorder = audio_recorder
        self.logger.info("🎤 Audio recorder connected to SocketIO client")
    
    def _setup_event_handlers(self):
        """Setup SocketIO event handlers."""
        
        @self.sio.event
        def connect():
            self.connection_lost = False
            print("✅ Connected to VITA server")
            self.logger.info("✅ Connected to VITA server")
        
        @self.sio.event
        def disconnect():
            self.connection_lost = True
            print("❌ Disconnected from VITA server - will attempt to reconnect")
            self.logger.info("❌ Disconnected from VITA server")
        
        @self.sio.event
        def text_stream_received(data):
            print(f"📝 Input text stream received: {data}")
        
        @self.sio.event
        def text_stream_complete(data):
            print(f"✅ Input text stream complete: {data}")
        
        @self.sio.event
        def audio_stream_received(data):
            pass
        
        @self.sio.event
        def audio_stream_complete(data):
            print(f"✅ Input audio stream complete: {data}")
        
        @self.sio.event
        def text_response_stream(data):
            self.last_data_time['timestamp'] = time.time()
            text_data = data.get('text')
            if text_data is None:
                print(f"✅ Text response stream complete: {data}")
                # Write complete text response to file
                if self.received_data['complete_text']:
                    try:
                        with open('logs/received_text.txt', 'a', encoding='utf-8') as f:
                            f.write(f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Complete text response:\n")
                            f.write(f"{self.received_data['complete_text']}\n")
                            f.write("="*80 + "\n")
                    except Exception as e:
                        print(f"❌ Error writing text to file: {e}")
            else:
                print(text_data, end='', flush=True)
                self.received_data['text_chunks'].append(text_data)
                self.received_data['complete_text'] += text_data
                
                # Write individual text chunk to file
                try:
                    with open('logs/received_text.txt', 'a', encoding='utf-8') as f:
                        f.write(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {text_data}")
                except Exception as e:
                    print(f"❌ Error writing text chunk to file: {e}")
        
        @self.sio.event
        def audio_response_stream(data):
            self.last_data_time['timestamp'] = time.time()
            audio_data = data.get('audio')
            if audio_data is None:
                print(f"✅ Audio response stream complete: {data}")
            else:
                self.received_data['audio_chunks'].extend(audio_data)
                self.received_data['complete_audio'].extend(audio_data)
                
                # Write audio data to the audio player for playback
                if self.audio_player is not None:
                    self.audio_player.write_audio(audio_data)
                    # Only log every 10th chunk to reduce verbosity
                    if hasattr(self, '_audio_chunk_count'):
                        self._audio_chunk_count += 1
                    else:
                        self._audio_chunk_count = 1
                    
                    if self._audio_chunk_count % 10 == 0:
                        buffer_count = self.audio_player.ring_buffer.get_count()
                        # print(f"🔊 Wrote {self._audio_chunk_count} audio chunks to ring buffer (total: {buffer_count}/{self.audio_player.ring_buffer.size})")
        
        @self.sio.event
        def robot_command(data):
            """Handle robot commands from tools via Socket.IO."""
            print("\n" + "="*60)
            print("🤖 ROBOT COMMAND RECEIVED")
            print("="*60)
            print(f"Session ID: {data.get('session_id', 'unknown')}")
            print(f"Tool: {data.get('tool_name', 'unknown')}")
            print(f"Server: {data.get('server', 'unknown')}")
            print(f"Message: {data.get('message', 'N/A')}")
            
            cmd = data.get('command', {})
            if cmd:
                print(f"Command Details:")
                print(f"  Left Stick: x={cmd.get('lx', 0):.2f}, y={cmd.get('ly', 0):.2f}")
                print(f"  Right Stick: x={cmd.get('rx', 0):.2f}, y={cmd.get('ry', 0):.2f}")
                print(f"  Keys: {cmd.get('keys', 0)}")
                print(f"  Rate: {cmd.get('rate', 10)} Hz")
                print(f"  Times: {cmd.get('times', 1)}")
            print("="*60 + "\n")
            
            # Store command for processing (don't execute immediately to avoid duplication)
            self.received_data['tool_results'].append(data)
            self.last_data_time['timestamp'] = time.time()
            print("📝 Robot command stored for processing...")
        
        @self.sio.event
        def error(data):
            print(f"❌ Error: {data}")
    
    def connect(self, server_url):
        """Connect to the VITA server."""
        self.sio.connect(server_url)
    
    def disconnect(self):
        """Disconnect from the VITA server."""
        self.sio.disconnect()
    
    def emit_audio_stream(self, audio_data, sample_rate):
        """Emit audio stream to server."""
        if self.sio.connected:
            self.audio_stream_count += 1
            self.sio.emit('audio_stream', {
                'audio': audio_data,
                'audio_sample_rate': sample_rate
            })
            return True
        return False
    
    def clear_received_data(self):
        """Clear all received data."""
        self.received_data['text_chunks'] = []
        self.received_data['complete_text'] = ''
        self.received_data['audio_chunks'] = []
        self.received_data['complete_audio'] = []
        self.received_data['tool_results'] = []
    
    def wait_for_responses(self, inactivity_timeout=10):
        """Wait for responses with a simple inactivity timeout."""
        print(f"⏳ Waiting for responses ({inactivity_timeout}s inactivity timeout)...")
        
        # Reset last data time
        self.last_data_time['timestamp'] = time.time()
        
        while True:
            time_since_last_data = time.time() - self.last_data_time['timestamp']
            
            if time_since_last_data >= inactivity_timeout:
                print(f"✅ No data received for {inactivity_timeout}s, test complete")
                return True
            
            time.sleep(0.5)

# ============================================================================
# Recording Class
# ============================================================================

class AudioRecorder:
    """Audio recording functionality with device management."""
    
    def __init__(self, input_gain=0.5, save_enabled=False, save_interval=20):
        self.input_gain = input_gain
        self.save_enabled = save_enabled
        self.save_interval = save_interval
        self.recording_buffer = []
        self.recording_start_time = None
        self.stream = None
        self.p = None
        self.logger = get_class_logger('AudioRecorder')
        self.device_index = None
        self.device_sample_rate = SAMPLE_RATE
        self.server_sample_rate = 16000
        
        # Device restart tracking
        self.last_successful_read = time.time()
        self.no_data_start_time = None
        self.restart_threshold = 1.0  # Restart if no data for 1 second
    
    def find_and_setup_device(self, device_preference='blink500b2'):
        """Find and setup the audio input device."""
        if device_preference == 'blink500b2':
            result = find_and_test_blink500b2_device()
            if result[0] is None:
                print("❌ Cannot access Blink500B2+ device.")
                return False
            else:
                self.device_index, self.device_sample_rate = result
                print(f"🎤 Using Blink500B2+ device (Index: {self.device_index}) at {self.device_sample_rate}Hz")
        else:
            self.device_index = None  # Use default device
            print("🎤 Using default input device")
        
        return True
    
    def start_recording(self):
        """Start audio recording."""
        try:
            import pyaudio
            self.p = pyaudio.PyAudio()
            
            # Calculate chunk size based on actual sample rate
            actual_chunk_size = int(self.device_sample_rate * CHUNK_DURATION)
            
            # Open audio stream with selected device
            self.stream = self.p.open(
                format=pyaudio.paFloat32,
                channels=1,
                rate=self.device_sample_rate,
                input=True,
                input_device_index=self.device_index,
                frames_per_buffer=actual_chunk_size
            )
            
            print(f"🎤 Recording started at {self.device_sample_rate}Hz...")
            print(f"🔧 Input gain set to {self.input_gain:.1f} ({self.input_gain*100:.0f}% of original level)")
            
            return True
        except Exception as e:
            print(f"❌ Error starting recording: {e}")
            return False
    
    def stop_recording(self):
        """Stop audio recording."""
        if self.stream:
            self.stream.stop_stream()
            self.stream.close()
            self.stream = None
        
        if self.p:
            self.p.terminate()
            self.p = None
        
        # Save any remaining audio in buffer
        if self.save_enabled and len(self.recording_buffer) > 0:
            print("\n💾 Saving final recording...")
            self._save_recording_buffer()
    
    def read_audio_chunk(self):
        """Read a chunk of audio data."""
        if not self.stream:
            return None
        
        try:
            actual_chunk_size = int(self.device_sample_rate * CHUNK_DURATION)
            
            # Check if enough data is available before reading (non-blocking check)
            if hasattr(self.stream, 'get_read_available'):
                available = self.stream.get_read_available()
                if available < actual_chunk_size:
                    # No data available - track this for device restart
                    self._handle_no_data()
                    return None  # Not enough data, return None instead of blocking
            
            audio_chunk = self.stream.read(actual_chunk_size, exception_on_overflow=False)
            
            # Convert to numpy array
            audio_data = np.frombuffer(audio_chunk, dtype=np.float32)
            
            # Apply input gain reduction
            audio_data = audio_data * self.input_gain
            
            # Resample audio to 16kHz for server compatibility
            if self.device_sample_rate != self.server_sample_rate:
                audio_data = resample_audio(audio_data, self.device_sample_rate, self.server_sample_rate)
            
            # Add to recording buffer for saving
            self._add_to_recording_buffer(audio_data)
            
            # Update successful read time
            self.last_successful_read = time.time()
            self.no_data_start_time = None  # Reset no-data tracking
            
            return audio_data.tolist()
            
        except Exception as e:
            print(f"⚠️ Error reading audio chunk: {e}")
            self._handle_no_data()
            return None
    
    def _handle_no_data(self):
        """Handle the case when no audio data is available."""
        current_time = time.time()
        
        # Start tracking no-data period
        if self.no_data_start_time is None:
            self.no_data_start_time = current_time
            return
        
        # Check if we've had no data for the restart threshold
        no_data_duration = current_time - self.no_data_start_time
        if no_data_duration >= self.restart_threshold:
            print(f"⚠️ No audio data for {no_data_duration:.1f}s - restarting audio device...")
            self._restart_audio_device()
            self.no_data_start_time = None  # Reset tracking
    
    def _restart_audio_device(self):
        """Restart the audio device when no data is received."""
        try:
            print("🔄 Restarting audio device...")
            
            # Stop and close current stream
            if self.stream:
                try:
                    self.stream.stop_stream()
                    self.stream.close()
                except:
                    pass
                self.stream = None
            
            # Small delay before restart
            time.sleep(0.1)
            
            # Recreate the stream
            if self.p:
                actual_chunk_size = int(self.device_sample_rate * CHUNK_DURATION)
                self.stream = self.p.open(
                    format=pyaudio.paFloat32,
                    channels=1,
                    rate=self.device_sample_rate,
                    input=True,
                    input_device_index=self.device_index,
                    frames_per_buffer=actual_chunk_size
                )
                print("✅ Audio device restarted successfully")
                
                # Reset tracking
                self.last_successful_read = time.time()
                self.no_data_start_time = None
            else:
                print("❌ Cannot restart - PyAudio instance not available")
                
        except Exception as e:
            print(f"❌ Failed to restart audio device: {e}")
            self.stream = None
    
    def _add_to_recording_buffer(self, audio_data):
        """Add audio data to the recording buffer."""
        if not self.save_enabled:
            return
        
        # Initialize start time if this is the first chunk
        if self.recording_start_time is None:
            self.recording_start_time = time.time()
        
        # Add audio data to buffer
        if isinstance(audio_data, list):
            self.recording_buffer.extend(audio_data)
        else:
            self.recording_buffer.extend(audio_data.tolist())
        
        # Check if it's time to save recording
        if len(self.recording_buffer) > 0:
            current_time = time.time()
            if self.recording_start_time is None:
                self.recording_start_time = current_time
            elif current_time - self.recording_start_time >= self.save_interval:
                print(f"\n💾 Auto-saving recording after {self.save_interval} seconds...")
                self._save_recording_buffer()
                # Clear the buffer and reset timer
                self.recording_buffer = []
                self.recording_start_time = current_time
    
    def _save_recording_buffer(self):
        """Save the current recording buffer to a timestamped WAV file."""
        if not self.save_enabled or len(self.recording_buffer) == 0:
            return
        
        try:
            import wave
            from datetime import datetime
            
            # Create recordings directory if it doesn't exist
            recordings_dir = "recordings"
            os.makedirs(recordings_dir, exist_ok=True)
            
            # Generate filename with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"recording_{timestamp}.wav"
            filepath = os.path.join(recordings_dir, filename)
            
            # Convert buffer to numpy array
            audio_data = np.array(self.recording_buffer, dtype=np.float32)
            
            # Convert to 16-bit PCM
            audio_int16 = (audio_data * 32767).astype(np.int16)
            
            # Save as WAV file
            with wave.open(filepath, 'wb') as wav_file:
                wav_file.setnchannels(1)  # Mono
                wav_file.setsampwidth(2)  # 16-bit
                wav_file.setframerate(SAMPLE_RATE)
                wav_file.writeframes(audio_int16.tobytes())
            
            # Calculate duration
            duration = len(self.recording_buffer) / SAMPLE_RATE
            
            print(f"\n💾 Saved recording: {filename} ({duration:.1f}s, {len(self.recording_buffer)} samples)")
            
        except Exception as e:
            print(f"\n❌ Error saving recording: {e}")


# ============================================================================
# Go2ROS Class for Robot Control (Updated to use ROS2 Node)
# ============================================================================

# Import the simplified ROS2 implementation
from go2_ros_simple import get_go2_ros_simple

class Go2ROS:
    """ROS2 interface for Go2 robot control via wireless controller topic.
    
    This class uses a simplified ROS2 implementation with proper message handling.
    """
    
    def __init__(self):
        self.logger = get_class_logger('Go2ROS')
        self.ros_simple = None
        
        try:
            self.ros_simple = get_go2_ros_simple()
            self.logger.info("✅ Go2ROS initialized with simplified ROS2 implementation")
        except Exception as e:
            self.logger.error(f"❌ Error initializing Go2ROS: {e}")
            raise RuntimeError(f"Failed to initialize Go2ROS: {e}")
    
    def publish_control(self, lx=0.0, ly=0.0, rx=0.0, ry=0.0, keys=0, rate=20, times=1):
        """Publish wireless controller command to ROS2 topic using simplified implementation."""
        if not self.ros_simple:
            raise RuntimeError("ROS2 implementation not initialized")
        
        return self.ros_simple.publish_control(lx, ly, rx, ry, keys, rate, times)
    
    def execute_tool_command(self, tool_result):
        """Execute a tool command from VITA server response using simplified implementation."""
        if not self.ros_simple:
            raise RuntimeError("ROS2 implementation not initialized")
        
        return self.ros_simple.execute_tool_command(tool_result)
    
    def stand_up(self):
        """Make the robot stand up from a fall."""
        self.logger.info("🤖 Standing up from fall")
        return self.publish_control(keys=1056, rate=10, times=5)
    
    def sit_down(self):
        """Make the robot sit down."""
        self.logger.info("🤖 Sitting down")
        return self.publish_control(keys=513, rate=10, times=5)
    
    def stretch(self):
        """Make the robot stretch."""
        self.logger.info("🤖 Stretching")
        return self.publish_control(keys=272, rate=10, times=5)
    
    def shake_hands(self):
        """Make the robot shake hands."""
        self.logger.info("🤖 Shaking hands")
        return self.publish_control(keys=528, rate=10, times=5)
    
    def show_love(self):
        """Make the robot show love."""
        self.logger.info("🤖 Showing love")
        return self.publish_control(keys=2064, rate=10, times=5)
    
    def pounce(self):
        """Make the robot pounce."""
        self.logger.info("🤖 Pouncing")
        return self.publish_control(keys=1025, rate=10, times=5)
    
    def jump_forward(self):
        """Make the robot jump forward."""
        self.logger.info("🤖 Jumping forward")
        return self.publish_control(keys=257, rate=10, times=5)
    
    def greet(self):
        """Make the robot greet."""
        self.logger.info("🤖 Greeting")
        return self.publish_control(keys=258, rate=10, times=5)
    
    def dance(self):
        """Make the robot dance."""
        self.logger.info("🤖 Dancing")
        return self.publish_control(keys=514, rate=10, times=5)
    
    def stop(self):
        """Stop the robot."""
        self.logger.info("🤖 Stopping")
        return self.publish_control(keys=0, rate=10, times=3)
    
    def cleanup(self):
        """Clean up resources when the Go2ROS instance is no longer needed."""
        try:
            if self.ros_simple:
                self.ros_simple.cleanup()
            self.logger.info("🧹 Go2ROS cleanup completed")
        except Exception as e:
            self.logger.error(f"❌ Error during cleanup: {e}")
