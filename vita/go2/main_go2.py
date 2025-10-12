#!/usr/bin/env python3
"""
VITA Go2 Client Application - Continuous Voice-Controlled Robot Interface

This application runs continuously, listening to microphone input and streaming it to
a VITA server. It receives text responses, audio feedback, and robot control commands
(tools) that can be executed on the Go2 robot.

Features:
- Continuous operation mode (always listening)
- Microphone audio input streaming (5-second sessions)
- Real-time text response streaming
- Live audio response playback (with buffering)
- Robot tool/command execution
- Bidirectional communication with VITA server
- Dedicated audio playback thread

Usage:
  python3 main.py                          # Connect to localhost:8081
  python3 main.py --server 192.168.1.100   # Connect to remote server
  python3 main.py -s 192.168.1.100         # Connect to remote server (short form)
  python3 main.py --port 8080              # Use custom port
  python3 main.py -s 10.0.0.5 -p 9000      # Custom server and port
  
  Press Ctrl+C to stop the application
"""

import socketio
import time
import numpy as np
import os
import argparse
import threading
import queue
from datetime import datetime

# Audio playback
try:
    import simpleaudio as sa
    AUDIO_PLAYBACK_AVAILABLE = True
except ImportError:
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

# Echo cancellation removed

# Create SocketIO client
sio = socketio.Client()

# Connection state
connection_lost = False

# Data collection for received responses
received_data = {
    'text_chunks': [],
    'complete_text': '',
    'audio_chunks': [],
    'complete_audio': [],
    'tool_results': []
}

# Track last data received time for timeout
last_data_time = {'timestamp': time.time()}

# Track audio streaming
audio_stream_count = 0

# Thread management
audio_thread = None
audio_thread_stop = threading.Event()

recording_thread = None
recording_thread_stop = threading.Event()
recording_queue = queue.Queue()

# Audio constants
SAMPLE_RATE = 16000
CHUNK_DURATION = 0.4  # seconds
CHUNK_SIZE = int(SAMPLE_RATE * CHUNK_DURATION)
INPUT_GAIN = 0.5  # Input gain multiplier (0.5 = 50% of original level)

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

# Ring buffer for audio playback
RING_BUFFER_SIZE = int(SAMPLE_RATE * 20)  # 20 seconds of audio
audio_ring_buffer = RingBuffer(RING_BUFFER_SIZE)

# Device selection
INPUT_DEVICE_INDEX = None  # None = use default device, 'blink500b2' = use Blink500B2+
BLINK500B2_DEVICE_NAME = "alsa_input.usb-Shenzhen_jiayz_photo_industrial_ltd_Blink500B2__XSP123456781001585002101FFFFFFfg-01.iec958-stereo"

# Spectrogram settings (disabled)
SPECTROGRAM_ENABLED = False

# Recording settings
RECORDING_SAVE_ENABLED = False
RECORDING_SAVE_INTERVAL = 20  # seconds
RECORDING_BUFFER = []
RECORDING_START_TIME = None

# Echo cancellation removed

# Audio amplification removed


def save_recording_to_file_with_buffer(buffer_to_save):
    """Save the provided buffer to a timestamped WAV file."""
    if not RECORDING_SAVE_ENABLED or len(buffer_to_save) == 0:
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
        audio_data = np.array(buffer_to_save, dtype=np.float32)
        
        # Convert to 16-bit PCM
        audio_int16 = (audio_data * 32767).astype(np.int16)
        
        # Save as WAV file
        with wave.open(filepath, 'wb') as wav_file:
            wav_file.setnchannels(1)  # Mono
            wav_file.setsampwidth(2)  # 16-bit
            wav_file.setframerate(SAMPLE_RATE)
            wav_file.writeframes(audio_int16.tobytes())
        
        # Calculate duration
        duration = len(buffer_to_save) / SAMPLE_RATE
        
        print(f"\n💾 Saved recording: {filename} ({duration:.1f}s, {len(buffer_to_save)} samples)")
        
    except Exception as e:
        print(f"\n❌ Error saving recording: {e}")

def save_recording_to_file():
    """Save the current recording buffer to a timestamped WAV file."""
    global RECORDING_BUFFER
    save_recording_to_file_with_buffer(RECORDING_BUFFER)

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

# Echo cancellation functions removed

# Audio amplification function removed

# Echo cancellation function removed

def add_audio_to_recording_buffer(audio_data):
    """Add audio data to the recording buffer."""
    global RECORDING_BUFFER, RECORDING_START_TIME, RECORDING_SAVE_ENABLED
    
    # Ensure RECORDING_BUFFER is initialized
    if 'RECORDING_BUFFER' not in globals():
        RECORDING_BUFFER = []
    
    if not RECORDING_SAVE_ENABLED:
        return
    
    # Initialize start time if this is the first chunk
    if RECORDING_START_TIME is None:
        RECORDING_START_TIME = time.time()
    
    # Add audio data to buffer
    if isinstance(audio_data, list):
        RECORDING_BUFFER.extend(audio_data)
    else:
        RECORDING_BUFFER.extend(audio_data.tolist())
    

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

def audio_playback_worker():
    """Dedicated thread for audio playback using ring buffer."""
    print("🎵 Audio playback thread started")
    
    try:
        while not audio_thread_stop.is_set():
            try:
                # Check ring buffer every 1 second
                time.sleep(0.1)
                
                # Read all available data from ring buffer (thread-safe)
                buffer_data = audio_ring_buffer.read_all()
                
                if AUDIO_PLAYBACK_AVAILABLE and len(buffer_data) > 0:
                    try:
                        # Play all data from the ring buffer
                        audio_array = np.array(buffer_data, dtype=np.float32)
                        audio_int16 = (audio_array * 32767).astype(np.int16)
                        
                        play_obj = sa.play_buffer(
                            audio_int16.tobytes(),
                            num_channels=1,
                            bytes_per_sample=2,
                            sample_rate=SAMPLE_RATE
                        )
                        play_obj.wait_done()
                        
                        print(f"🔊 Played {len(buffer_data)} samples from ring buffer (buffer status: {audio_ring_buffer.get_count()}/{audio_ring_buffer.size})")
                        
                    except Exception as e:
                        print(f"⚠️  Error playing audio from ring buffer: {e}")
                
            except Exception as e:
                print(f"⚠️ Error in audio playback thread: {e}")
                
    except Exception as e:
        print(f"❌ Error initializing audio playback thread: {e}")
    finally:
        print("🎵 Audio playback thread stopped")

# ============================================================================
# Thread Management Functions
# ============================================================================

def start_audio_thread():
    """Start the audio playback thread."""
    global audio_thread
    
    if audio_thread is None or not audio_thread.is_alive():
        audio_thread_stop.clear()
        audio_thread = threading.Thread(target=audio_playback_worker, daemon=True)
        audio_thread.start()

def stop_audio_thread():
    """Stop the audio playback thread."""
    global audio_thread
    
    if audio_thread is not None and audio_thread.is_alive():
        # Signal thread to stop
        audio_thread_stop.set()
        audio_thread.join(timeout=2.0)
        audio_thread = None

def start_recording_thread():
    """Start the recording thread."""
    global recording_thread
    
    if recording_thread is None or not recording_thread.is_alive():
        recording_thread_stop.clear()
        recording_thread = threading.Thread(target=recording_worker, daemon=True)
        recording_thread.start()

def stop_recording_thread():
    """Stop the recording thread."""
    global recording_thread
    
    if recording_thread is not None and recording_thread.is_alive():
        # Signal thread to stop
        recording_thread_stop.set()
        recording_thread.join(timeout=2.0)
        recording_thread = None

def start_all_threads():
    """Start both audio threads."""
    if AUDIO_PLAYBACK_AVAILABLE:
        start_audio_thread()
    if AUDIO_RECORDING_AVAILABLE:
        start_recording_thread()

def stop_all_threads():
    """Stop both audio threads."""
    stop_audio_thread()
    stop_recording_thread()

# ============================================================================
# Thread Worker Functions
# ============================================================================

def recording_worker():
    """Dedicated thread for recording from microphone and streaming to server."""
    global RECORDING_BUFFER, RECORDING_START_TIME, INPUT_GAIN, audio_stream_count, connection_lost
    print("🎤 Recording thread started")
    
    try:
        import pyaudio
        
        # Select device based on command-line argument
        device_sample_rate = SAMPLE_RATE  # Default to 16000Hz
        if INPUT_DEVICE_INDEX == 'blink500b2':
            result = find_and_test_blink500b2_device()
            if result[0] is None:
                print("❌ Cannot access Blink500B2+ device. Exiting...")
                return
            else:
                device_index, device_sample_rate = result
                print(f"🎤 Using Blink500B2+ device (Index: {device_index}) at {device_sample_rate}Hz")
        else:
            device_index = None  # Use default device
            print("🎤 Using default input device")
        
        # Force 16kHz for server compatibility
        server_sample_rate = 16000
        print(f"🔧 Forcing server sample rate to {server_sample_rate}Hz for compatibility")
        
        # Echo cancellation removed
        
        # Initialize PyAudio
        p = pyaudio.PyAudio()
        
        # Calculate chunk size based on actual sample rate
        actual_chunk_size = int(device_sample_rate * CHUNK_DURATION)
        
        # Open audio stream with selected device
        stream = p.open(
            format=pyaudio.paFloat32,
            channels=1,
            rate=device_sample_rate,
            input=True,
            input_device_index=device_index,
            frames_per_buffer=actual_chunk_size
        )
        
        if device_index is not None:
            device_name = "Blink500B2+ (via default device)" if INPUT_DEVICE_INDEX == 'blink500b2' else "default device"
        else:
            device_name = "default device"
        print(f"🎤 Recording from {device_name} at {device_sample_rate}Hz...")
        print(f"🔧 Input gain set to {INPUT_GAIN:.1f} ({INPUT_GAIN*100:.0f}% of original level)")
        print("🔍 Recording thread ready - starting audio capture loop...")
        
        while not recording_thread_stop.is_set():
            try:
                # Read audio chunk
                audio_chunk = stream.read(actual_chunk_size, exception_on_overflow=False)
                
                # Convert to numpy array
                audio_data = np.frombuffer(audio_chunk, dtype=np.float32)
                
                # Debug: Show first few audio chunks being processed
                if audio_stream_count == 0 and len(audio_data) > 0:
                    print(f"🔍 Processing first audio chunk: {len(audio_data)} samples, max amplitude: {np.max(np.abs(audio_data)):.4f}")

                # Apply input gain reduction
                audio_data = audio_data * INPUT_GAIN

                # Resample audio to 16kHz for server compatibility
                if device_sample_rate != server_sample_rate:
                    audio_data = resample_audio(audio_data, device_sample_rate, server_sample_rate)

                # Add to recording buffer for saving (use raw audio)
                add_audio_to_recording_buffer(audio_data)
                
                # Check if it's time to save recording (every 30 seconds)
                if RECORDING_SAVE_ENABLED and len(RECORDING_BUFFER) > 0:
                    current_time = time.time()
                    if RECORDING_START_TIME is None:
                        RECORDING_START_TIME = current_time
                    elif current_time - RECORDING_START_TIME >= RECORDING_SAVE_INTERVAL:
                        from datetime import datetime
                        print(f"\n💾 Auto-saving recording after {RECORDING_SAVE_INTERVAL} seconds... at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
                        
                        # Save the trimmed buffer
                        save_recording_to_file_with_buffer(RECORDING_BUFFER)
                        
                        # Clear the original buffer and reset timer
                        RECORDING_BUFFER = []
                        RECORDING_START_TIME = current_time
                
                # Stream to server (only if connected)
                if sio.connected:
                    audio_stream_count += 1
                    sio.emit('audio_stream', {
                        'audio': audio_data.tolist(),
                        'audio_sample_rate': server_sample_rate
                    })
                    # Print every time audio is sent
                    # print(f"🎤 Sent audio chunk #{audio_stream_count} to server ({len(audio_data)} samples)")
                else:
                    # Debug: Show why audio is not being streamed (show every 50 chunks)
                    if audio_stream_count % 50 == 0:
                        print(f"🔍 Debug: sio.connected = {sio.connected}, connection_lost = {connection_lost}")
                        print("🔍 Audio not streaming - connection not ready")
                # Continue recording even when disconnected (for auto-reconnect)
                
            except Exception as e:
                print(f"⚠️ Error in recording thread: {e}")
                # Check if it's a stream closed error
                if "Stream closed" in str(e) or "Errno -9988" in str(e):
                    print("🔄 Stream closed, attempting to reopen audio device...")
                    try:
                        # Clean up current stream
                        if 'stream' in locals():
                            stream.stop_stream()
                            stream.close()
                        if 'p' in locals():
                            p.terminate()
                        
                        # Reopen the audio device
                        p = pyaudio.PyAudio()
                        stream = p.open(
                            format=pyaudio.paFloat32,
                            channels=1,
                            rate=device_sample_rate,
                            input=True,
                            input_device_index=device_index,
                            frames_per_buffer=actual_chunk_size
                        )
                        print("✅ Audio device reopened successfully")
                        time.sleep(0.1)  # Small delay to ensure device is ready
                        continue
                    except Exception as reopen_error:
                        print(f"❌ Failed to reopen audio device: {reopen_error}")
                        break
                else:
                    # For other errors, just continue
                    continue

        # Cleanup
        if 'stream' in locals():
            stream.stop_stream()
            stream.close()
        if 'p' in locals():
            p.terminate()
        
        # Save any remaining audio in buffer
        if RECORDING_SAVE_ENABLED and len(RECORDING_BUFFER) > 0:
            print("\n💾 Saving final recording...")
            save_recording_to_file()
        
    except Exception as e:
        print(f"❌ Error initializing recording thread: {e}")
    finally:
        print("🎤 Recording thread stopped")

# ============================================================================
# Socket.IO Event Handlers
# ============================================================================

@sio.event
def connect():
    global connection_lost
    connection_lost = False
    print("✅ Connected to VITA server")

@sio.event
def disconnect():
    global connection_lost
    connection_lost = True
    print("❌ Disconnected from VITA server - will attempt to reconnect")

# Input streaming acknowledgments
@sio.event
def text_stream_received(data):
    print(f"📝 Input text stream received: {data}")

@sio.event
def text_stream_complete(data):
    print(f"✅ Input text stream complete: {data}")

@sio.event
def audio_stream_received(data):
    # print(f"🎵 Input audio stream received: {data}")
    pass

@sio.event
def audio_stream_complete(data):
    print(f"✅ Input audio stream complete: {data}")

# Output streaming responses (server → client)
@sio.event
def text_response_stream(data):
    last_data_time['timestamp'] = time.time()
    text_data = data.get('text')
    if text_data is None:
        print(f"✅ Text response stream complete: {data}")
    else:
        print(text_data, end='', flush=True)
        received_data['text_chunks'].append(text_data)
        received_data['complete_text'] += text_data

@sio.event
def audio_response_stream(data):
    last_data_time['timestamp'] = time.time()
    audio_data = data.get('audio')
    if audio_data is None:
        print(f"✅ Audio response stream complete: {data}")
    else:
        received_data['audio_chunks'].extend(audio_data)
        received_data['complete_audio'].extend(audio_data)
        
        # Add audio data to ring buffer for playback (thread-safe)
        if AUDIO_PLAYBACK_AVAILABLE and audio_data:
            buffer_was_full = audio_ring_buffer.write(audio_data)
            if buffer_was_full:
                print("⚠️  Ring buffer was full - some audio data may have been overwritten")

# Tool/Robot command responses
@sio.event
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
    
    # Store command
    received_data['tool_results'].append(data)
    last_data_time['timestamp'] = time.time()

@sio.event
def error(data):
    print(f"❌ Error: {data}")

# ============================================================================
# Main Functions
# ============================================================================

def main(server='127.0.0.1', port=8081):
    """Run VITA Go2 voice control application continuously.
    
    Args:
        server (str, optional): Server hostname or IP address. Defaults to '127.0.0.1'.
        port (int, optional): Server port number. Defaults to 8081.
    """
    try:
        server_url = f'http://{server}:{port}'
        print("="*80)
        print("🚀 VITA Go2 Voice Control Application - Continuous Mode")
        print("="*80)
        
        # List available devices first
        print("\n🔍 Checking audio devices...")
        list_available_devices()
        
        # Test Blink500B2+ device if requested
        if INPUT_DEVICE_INDEX == 'blink500b2':
            print("\n🔍 Testing Blink500B2+ device...")
            test_result = find_and_test_blink500b2_device()
            if test_result[0] is None:
                print("❌ Cannot access Blink500B2+ device. Exiting...")
                return
            print("✅ Blink500B2+ device is ready!")
        
        # Auto-reconnect loop
        first_connection = True
        threads_started = False
        while True:
            try:
                if not first_connection:
                    print(f"🔄 Attempting to reconnect to {server_url}...")
                else:
                    print(f"\n🔌 Connecting to VITA server at {server_url}...")
                    first_connection = False
                
                sio.connect(server_url)
                print("✅ Connected successfully!")
                
                # Start threads only on first connection
                if not threads_started:
                    print("\n" + "="*80)
                    print("💬 Application is now running continuously")
                    print("🎤 Recording thread: Continuously streams microphone audio to server")
                    print("🔊 Playback thread: Continuously plays audio responses from server")
                    print("🔄 Auto-reconnect: Will retry connection every 1 second if disconnected")
                    print("⌨️  Press Ctrl+C to stop")
                    print("="*80 + "\n")
                    
                    # Show recording save status
                    if RECORDING_SAVE_ENABLED:
                        print(f"💾 Audio files will be saved every {RECORDING_SAVE_INTERVAL} seconds")
                    else:
                        print("💾 Audio recording save is disabled")
                    
                    print("🔊 Starting continuous audio threads...")
                    start_all_threads()
                    threads_started = True
                else:
                    print("🔄 Reconnected successfully!")
                
                # Keep the application running while connected
                try:
                    while True:
                        # Check if connection is lost
                        if connection_lost:
                            print("🔌 Connection lost, attempting to reconnect...")
                            break
                        time.sleep(1)
                except KeyboardInterrupt:
                    raise KeyboardInterrupt
                    
            except KeyboardInterrupt:
                raise KeyboardInterrupt
            except Exception as e:
                print(f"❌ Connection failed: {e}")
                print("🔄 Retrying in 1 second...")
                time.sleep(1)
                continue
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Keyboard interrupt received")
        print("🛑 Stopping application...")
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # Stop both threads
        print("🔊 Stopping all audio threads...")
        stop_all_threads()
        
        sio.disconnect()
        print("🔌 Disconnected from server")
        print("👋 Goodbye!")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(
        description="VITA Go2 Voice Control Application",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 main.py                                  # Connect to localhost:8081, use Blink500B2+, no recording save
  python3 main.py --server 192.168.1.100           # Connect to remote server, use Blink500B2+
  python3 main.py -s 192.168.1.100 -p 8080         # Connect to remote server (short form)
  python3 main.py --device default                 # Use default input device instead
  python3 main.py -d blink500b2                    # Use Blink500B2+ device (default)
  python3 main.py --save-recordings                # Enable saving recorded audio to files
  python3 main.py --recording-interval 60          # Save recordings every 60 seconds instead of 20
  python3 main.py --input-gain 0.3                 # Reduce input gain to 30% (quieter microphone)
  python3 main.py --input-gain 1.0                 # Use full input gain (100%)
  python3 main.py --list-speakers                  # List available audio output devices
        """
    )
    
    parser.add_argument(
        '--server', '-s',
        type=str,
        default='127.0.0.1',
        help='Server hostname or IP address (default: 127.0.0.1)'
    )
    
    parser.add_argument(
        '--port', '-p',
        type=int,
        default=8081,
        help='Server port number (default: 8081)'
    )
    
    parser.add_argument(
        '--device', '-d',
        type=str,
        choices=['default', 'blink500b2'],
        default='blink500b2',
        help='Audio input device: default or blink500b2 (default: blink500b2)'
    )
    
    
    parser.add_argument(
        '--save-recordings',
        action='store_true',
        default=False,
        help='Save recorded audio to files every 30 seconds (default: disabled)'
    )
    
    parser.add_argument(
        '--no-save-recordings',
        action='store_true',
        help='Explicitly disable saving recorded audio to files (default behavior)'
    )
    
    parser.add_argument(
        '--recording-interval',
        type=int,
        default=10,
        help='Recording save interval in seconds (default: 10)'
    )
    
    parser.add_argument(
        '--input-gain',
        type=float,
        default=0.5,
        help='Input gain multiplier for microphone (0.1-2.0, default: 0.5)'
    )
    
    # Echo cancellation arguments removed
    
    parser.add_argument(
        '--list-speakers',
        action='store_true',
        help='List available audio output devices (speakers) and exit'
    )
    
    args = parser.parse_args()
    
    # Handle list-speakers option
    if args.list_speakers:
        print("🔊 Listing available audio output devices...")
        list_available_speakers()
        exit(0)
    
    # Set global device preference
    if args.device == 'blink500b2':
        INPUT_DEVICE_INDEX = 'blink500b2'  # Special marker to use Blink500B2+
    else:
        INPUT_DEVICE_INDEX = None  # Use default device
    
    
    # Set recording save preference
    if args.no_save_recordings:
        RECORDING_SAVE_ENABLED = False
    else:
        RECORDING_SAVE_ENABLED = args.save_recordings
    
    # Set recording interval
    RECORDING_SAVE_INTERVAL = args.recording_interval
    
    # Set input gain
    INPUT_GAIN = args.input_gain
    
    # Echo cancellation removed
    
    main(server=args.server, port=args.port)