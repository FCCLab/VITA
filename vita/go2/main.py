#!/usr/bin/env python3
"""
VITA Go2 Client Application - Voice-Controlled Robot Interface

This application connects to a VITA server and enables voice-controlled robot commands.
It streams audio input to the server and receives text responses, audio feedback, and
robot control commands (tools) that can be executed on the Go2 robot.

Features:
- Audio input streaming for voice commands
- Real-time text response streaming
- Audio response playback
- Robot tool/command execution
- Bidirectional communication with VITA server

Usage:
  python3 main.py                          # Connect to localhost:8081
  python3 main.py --server 192.168.1.100   # Connect to remote server
  python3 main.py -s 192.168.1.100         # Connect to remote server (short form)
  python3 main.py --port 8080              # Use custom port
  python3 main.py -s 10.0.0.5 -p 9000      # Custom server and port
"""

import socketio
import time
import numpy as np
import wave
import os
import argparse
import json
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

# Create SocketIO client
sio = socketio.Client()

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

# Audio playback queue and thread
audio_queue = queue.Queue()
audio_thread = None
audio_thread_stop = threading.Event()

def audio_playback_worker():
    """Dedicated thread for audio playback from queue."""
    print("🎵 Audio playback thread started")
    
    buffer = []
    TIME_TO_BUFFER = 1
    min_buffer_size = 16*10**3 * TIME_TO_BUFFER  # 0.5 seconds at 16kHz sample rate
    
    while not audio_thread_stop.is_set():
        try:
            # Get audio data from queue with timeout
            audio_data = audio_queue.get(timeout=0.1)
            
            if audio_data is None:
                # None is the signal to stop - play any remaining buffer
                if AUDIO_PLAYBACK_AVAILABLE and len(buffer) > 0:
                    try:
                        audio_array = np.array(buffer, dtype=np.float32)
                        audio_int16 = (audio_array * 32767).astype(np.int16)
                        play_obj = sa.play_buffer(
                            audio_int16.tobytes(),
                            num_channels=1,
                            bytes_per_sample=2,
                            sample_rate=16000
                        )
                        play_obj.wait_done()
                        print("🔊 Played remaining buffered audio")
                    except Exception as e:
                        print(f"⚠️  Error playing remaining audio: {e}")
                break
            
            if AUDIO_PLAYBACK_AVAILABLE and len(audio_data) > 0:
                # Add received data to buffer
                buffer.extend(audio_data)
                
                # Only play if we have at least 0.5 seconds of audio
                if len(buffer) >= min_buffer_size:
                    try:
                        # Play all buffered audio
                        audio_array = np.array(buffer, dtype=np.float32)
                        audio_int16 = (audio_array * 32767).astype(np.int16)
                        
                        play_obj = sa.play_buffer(
                            audio_int16.tobytes(),
                            num_channels=1,
                            bytes_per_sample=2,
                            sample_rate=16000
                        )
                        play_obj.wait_done()
                        
                        # Clear buffer after playing
                        buffer = []
                        
                    except Exception as e:
                        print(f"⚠️  Error playing audio chunk: {e}")
            
            audio_queue.task_done()
            
        except queue.Empty:
            continue
    
    print("🎵 Audio playback thread stopped")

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
        audio_queue.put(None)  # Sentinel value
        audio_thread.join(timeout=2.0)
        audio_thread = None

# ============================================================================
# Socket.IO Event Handlers
# ============================================================================

@sio.event
def connect():
    print("✅ Connected to VITA server")

@sio.event
def disconnect():
    print("❌ Disconnected from VITA server")

# Input streaming acknowledgments
@sio.event
def text_stream_received(data):
    print(f"📝 Input text stream received: {data}")

@sio.event
def text_stream_complete(data):
    print(f"✅ Input text stream complete: {data}")

@sio.event
def audio_stream_received(data):
    print(f"🎵 Input audio stream received: {data}")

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
        
        # Put audio chunk in queue for playback thread
        if AUDIO_PLAYBACK_AVAILABLE and audio_data:
            audio_queue.put(audio_data)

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
# Utility Functions
# ============================================================================

def load_asset_audio(filename="LJ018-0288.wav"):
    """Load audio from asset directory."""
    try:
        import soundfile as sf
        asset_path = f"../server/asset/{filename}"
        if os.path.exists(asset_path):
            audio_data, audio_sample_rate = sf.read(asset_path)
            return audio_data.tolist(), audio_sample_rate
        else:
            print(f"❌ Asset audio file not found: {asset_path}")
            return None, None
    except Exception as e:
        print(f"❌ Error loading asset audio {filename}: {e}")
        return None, None

def save_received_text(filename="received_text.txt"):
    """Save received text data to file."""
    if received_data['complete_text']:
        try:
            import os
            from datetime import datetime
            
            # Create logs/client directory if it doesn't exist
            client_dir = "logs/client"
            try:
                os.makedirs(client_dir, exist_ok=True)
            except PermissionError:
                # Fallback to current directory if logs/client is not writable
                client_dir = "client"
                os.makedirs(client_dir, exist_ok=True)
                print(f"⚠️ Could not create logs/client, using {client_dir} instead")
            
            # Generate filename with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            base_name = os.path.splitext(filename)[0]
            ext = os.path.splitext(filename)[1]
            timestamped_filename = f"{timestamp}_{base_name}{ext}"
            filepath = os.path.join(client_dir, timestamped_filename)
            
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(received_data['complete_text'])
            print(f"💾 Text saved to {filepath}")
        except Exception as e:
            print(f"❌ Error saving text: {e}")

def save_received_audio(filename="received_audio.wav"):
    """Save received audio data to file."""
    if received_data['complete_audio']:
        try:
            # Create logs/client directory if it doesn't exist
            client_dir = "logs/client"
            try:
                os.makedirs(client_dir, exist_ok=True)
            except PermissionError:
                # Fallback to current directory if logs/client is not writable
                client_dir = "client"
                os.makedirs(client_dir, exist_ok=True)
                print(f"⚠️ Could not create logs/client, using {client_dir} instead")
            
            # Generate filename with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            base_name = os.path.splitext(filename)[0]
            ext = os.path.splitext(filename)[1]
            timestamped_filename = f"{timestamp}_{base_name}{ext}"
            filepath = os.path.join(client_dir, timestamped_filename)
            
            audio_data = np.array(received_data['complete_audio'], dtype=np.float32)
            with wave.open(filepath, 'wb') as wav_file:
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)
                wav_file.setframerate(16000)
                wav_file.writeframes((audio_data * 32767).astype(np.int16).tobytes())
            print(f"💾 Audio saved to {filepath}")
        except Exception as e:
            print(f"❌ Error saving audio: {e}")

def clear_received_data():
    """Clear all received data."""
    received_data['text_chunks'] = []
    received_data['complete_text'] = ''
    received_data['audio_chunks'] = []
    received_data['complete_audio'] = []
    received_data['tool_results'] = []
    
    # Clear audio queue
    while not audio_queue.empty():
        try:
            audio_queue.get_nowait()
            audio_queue.task_done()
        except queue.Empty:
            break

def wait_for_responses(inactivity_timeout=10):
    """Wait for responses with a simple inactivity timeout.
    
    Waits until no data has been received for the specified timeout period.
    
    Args:
        inactivity_timeout: Seconds to wait after last data received (default: 10)
        
    Returns:
        True when inactivity timeout is reached
    """
    print(f"⏳ Waiting for responses ({inactivity_timeout}s inactivity timeout)...")
    
    # Reset last data time
    last_data_time['timestamp'] = time.time()
    
    while True:
        time_since_last_data = time.time() - last_data_time['timestamp']
        
        if time_since_last_data >= inactivity_timeout:
            print(f"✅ No data received for {inactivity_timeout}s, test complete")
            return True
        
        time.sleep(0.5)

# ============================================================================
# Application Functions
# ============================================================================

def process_audio_command():
    """Process audio input and receive robot control commands with audio/text feedback"""
    print("\n🤖 Processing voice command...")
    print("=" * 60)
    
    if AUDIO_PLAYBACK_AVAILABLE:
        print("🔊 Live audio streaming enabled (0.5s buffer)")
        start_audio_thread()
    else:
        print("⚠️  Audio playback disabled (simpleaudio not installed)")
    
    clear_received_data()
    
    # Stream audio input
    print("🎵 Streaming audio input...")
    audio_data, audio_sample_rate = load_asset_audio("luvvoice-who-are-you.wav")
    if audio_data is None:
        print("❌ Could not load asset audio")
        return
    
    # Stream audio in chunks
    chunk_size = len(audio_data) // 4
    print(f"   Audio: {len(audio_data)} samples at {audio_sample_rate} Hz")
    
    for i in range(4):
        start_idx = i * chunk_size
        end_idx = start_idx + chunk_size if i < 3 else len(audio_data)
        chunk = audio_data[start_idx:end_idx]
        
        sio.emit('audio_stream', {
            'audio': chunk,
            'audio_sample_rate': audio_sample_rate
        })
        time.sleep(0.4)
        print(f"   Sent audio chunk {i+1}/4: {len(chunk)} samples")

    # Wait for text and audio responses using flag-based waiting
    success = wait_for_responses(inactivity_timeout=10)
    
    # Display results
    print("\n📊 Response Summary:")
    print(f"   Text response: {len(received_data['complete_text'])} characters")
    print(f"   Audio response: {len(received_data['complete_audio'])} samples")
    print(f"   Robot commands: {len(received_data.get('tool_results', []))}")
    print(f"   Status: {'✅ Success' if success else '⚠️ Timeout'}")
    
    if received_data['complete_text']:
        print(f"\n💬 Text Response:")
        print(f"   {received_data['complete_text']}")
    
    if received_data.get('tool_results'):
        print(f"\n🤖 Robot Commands Received:")
        for tool_result in received_data['tool_results']:
            tool_name = tool_result.get('tool_name', 'unknown')
            message = tool_result.get('message', 'N/A')
            print(f"   • {tool_name}: {message}")
    
    # Note: Audio is played in real-time via dedicated playback thread
    
    # Wait for audio queue to be empty (all audio played)
    if AUDIO_PLAYBACK_AVAILABLE and not audio_queue.empty():
        print("\n⏳ Waiting for audio playback to complete...")
        audio_queue.join()
        print("✅ Audio playback complete")
    
    # Save responses
    save_received_text("vita_text_response.txt")
    save_received_audio("vita_audio_response.wav")


# ============================================================================
# Main Functions
# ============================================================================

def main(server='127.0.0.1', port=8081):
    """Run VITA Go2 voice control application.
    
    Args:
        server (str, optional): Server hostname or IP address. Defaults to '127.0.0.1'.
        port (int, optional): Server port number. Defaults to 8081.
    """
    try:
        server_url = f'http://{server}:{port}'
        print("="*80)
        print("🚀 VITA Go2 Voice Control Application")
        print("="*80)
        print(f"🔌 Connecting to VITA server at {server_url}...")
        sio.connect(server_url)
        print("✅ Connected successfully!")
        
        # Run the main audio command processing
        process_audio_command()
        
        print("\n" + "="*80)
        print("✅ Command processing completed!")
        print("="*80)
        print("\n💾 Responses saved to:")
        print("   - vita_text_response.txt")
        print("   - vita_audio_response.wav")
        print("🔊 Audio was also played in real-time")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # Stop audio playback thread
        stop_audio_thread()
        
        sio.disconnect()
        print("🔌 Disconnected from server")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(
        description="VITA Go2 Voice Control Application",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 main.py                                  # Connect to localhost:8081
  python3 main.py --server 192.168.1.100           # Connect to remote server
  python3 main.py -s 192.168.1.100 -p 8080         # Connect to remote server (short form)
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
    
    args = parser.parse_args()
    
    main(server=args.server, port=args.port)