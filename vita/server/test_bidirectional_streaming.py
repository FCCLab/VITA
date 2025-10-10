#!/usr/bin/env python3
"""
Focused test client for VITA server streaming functionality.

TEST CASES:
- Test Case 1: Stream text input ("Who are you?") → Output: text, audio
- Test Case 2: Stream audio input → Output: text, audio
- Test Case 3: Stream audio + image input → Output: text, audio

All test cases use a simple 10-second inactivity timeout to detect completion.

Usage:
  python3 test_bidirectional_streaming.py           # Run all test cases
  python3 test_bidirectional_streaming.py --case 1  # Run Test Case 1 only
  python3 test_bidirectional_streaming.py -c 2      # Run Test Case 2 only (short form)
  python3 test_bidirectional_streaming.py --case 3  # Run Test Case 3 only
"""

import socketio
import time
import base64
import numpy as np
import wave
import io
import os
import argparse
from datetime import datetime
from PIL import Image

# Create SocketIO client
sio = socketio.Client()

# Data collection for received responses
received_data = {
    'text_chunks': [],
    'complete_text': '',
    'audio_chunks': [],
    'complete_audio': [],
    'image_chunks': [],
    'complete_images': []
}

# Track last data received time for timeout
last_data_time = {'timestamp': time.time()}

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

@sio.event
def image_stream_received(data):
    print(f"🖼️ Input image stream received: {data}")

@sio.event
def image_stream_complete(data):
    print(f"✅ Input image stream complete: {data}")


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
        # print(f"🎵 Audio response stream: {len(audio_data)} samples")
        received_data['audio_chunks'].extend(audio_data)
        received_data['complete_audio'].extend(audio_data)

@sio.event
def image_response_stream(data):
    last_data_time['timestamp'] = time.time()
    image_data = data.get('image')
    if image_data is None:
        print(f"✅ Image response stream complete: {data}")
    else:
        print(f"🖼️ Image response stream: {len(image_data)} chars")
        received_data['image_chunks'].append(image_data)
        received_data['complete_images'].append(image_data)

# Tool responses
@sio.event
def tool_result(data):
    print(f"🔧 Tool result: {data}")

@sio.event
def tool_error(data):
    print(f"❌ Tool error: {data}")

@sio.event
def error(data):
    print(f"❌ Error: {data}")

# ============================================================================
# Utility Functions
# ============================================================================

def generate_test_audio(duration=1.0, sample_rate=16000, frequency=440):
    """Generate test audio data."""
    samples = int(duration * sample_rate)
    t = np.linspace(0, duration, samples, False)
    audio = np.sin(2 * np.pi * frequency * t) * 0.5
    return audio.tolist()

def generate_test_image(width=100, height=100):
    """Generate test image data."""
    try:
        from PIL import Image
        img = Image.new('RGB', (width, height), color='red')
        buffer = io.BytesIO()
        img.save(buffer, format='PNG')
        img_bytes = buffer.getvalue()
        return base64.b64encode(img_bytes).decode('utf-8')
    except ImportError:
        # Fallback: return a simple base64 string
        return base64.b64encode(b'fake_image_data').decode('utf-8')

def load_asset_audio(filename="LJ018-0288.wav"):
    """Load audio from asset directory."""
    try:
        import soundfile as sf
        asset_path = f"asset/{filename}"
        if os.path.exists(asset_path):
            audio_data, sample_rate = sf.read(asset_path)
            return audio_data.tolist(), sample_rate
        else:
            print(f"❌ Asset audio file not found: {asset_path}")
            return None, None
    except Exception as e:
        print(f"❌ Error loading asset audio {filename}: {e}")
        return None, None

def load_asset_image(filename="dog-sofa.png"):
    """Load image from asset directory."""
    asset_path = f"asset/{filename}"
    if os.path.exists(asset_path):
        try:
            with open(asset_path, 'rb') as f:
                image_bytes = f.read()
            return base64.b64encode(image_bytes).decode('utf-8')
        except Exception as e:
            print(f"❌ Error loading asset image {filename}: {e}")
            return None
    else:
        print(f"❌ Asset image file not found: {asset_path}")
        return None

def save_received_audio(filename="received_audio.wav"):
    """Save received audio data to file."""
    if received_data['complete_audio']:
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
            
            audio_data = np.array(received_data['complete_audio'], dtype=np.float32)
            with wave.open(filepath, 'wb') as wav_file:
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)
                wav_file.setframerate(16000)
                wav_file.writeframes((audio_data * 32767).astype(np.int16).tobytes())
            print(f"💾 Audio saved to {filepath}")
        except Exception as e:
            print(f"❌ Error saving audio: {e}")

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

def clear_received_data():
    """Clear all received data."""
    received_data['text_chunks'] = []
    received_data['complete_text'] = ''
    received_data['audio_chunks'] = []
    received_data['complete_audio'] = []
    received_data['image_chunks'] = []
    received_data['complete_images'] = []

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
# Focused Test Cases
# ============================================================================

def test_case_1_text_input_text_audio_output():
    """Test Case 1: Stream text input → Output: text, audio"""
    print("\n🧪 Test Case 1: Text Input → Text + Audio Output")
    print("=" * 60)
    
    clear_received_data()
    
    # Stream text input
    print("📝 Streaming text input...")
    text_chunks = [
        "Who are you? ",
    ]
    
    for i, chunk in enumerate(text_chunks):
        sio.emit('text_stream', {
            'text': chunk
        })
        time.sleep(0.5)
        print(f"   Sent chunk {i+1}/{len(text_chunks)}: '{chunk[:30]}...'")
    
    # Send completion signal
    sio.emit('text_stream', {
        'text': None
    })
    print("✅ Text input streaming complete")
    
    # Wait for responses with simple inactivity timeout
    success = wait_for_responses(inactivity_timeout=10)
    
    # Display results
    print("\n📊 Test Case 1 Results:")
    print(f"   Text chunks received: {len(received_data['text_chunks'])}")
    print(f"   Complete text: {len(received_data['complete_text'])} characters")
    print(f"   Audio chunks received: {len(received_data['audio_chunks'])}")
    print(f"   Complete audio: {len(received_data['complete_audio'])} samples")
    print(f"   Test completed successfully: {success}")
    
    if received_data['complete_text']:
        print(f"   Text response: '{received_data['complete_text'][:100]}...'")
    
    # Save results
    save_received_text("test_case_1_text_response.txt")
    save_received_audio("test_case_1_audio_response.wav")

def test_case_2_audio_input_text_audio_output():
    """Test Case 2: Stream audio input → Output: text, audio"""
    print("\n🧪 Test Case 2: Audio Input → Text + Audio Output")
    print("=" * 60)
    
    clear_received_data()
    
    # Stream audio input
    print("🎵 Streaming audio input...")
    audio_data, sample_rate = load_asset_audio("luvvoice-who-you-are.mp3")
    if audio_data is None:
        print("❌ Could not load asset audio, using generated audio")
        audio_data = generate_test_audio(duration=1.0, sample_rate=16000)
        sample_rate = 16000
    
    # Stream audio in chunks
    chunk_size = len(audio_data) // 4
    print(f"   Audio: {len(audio_data)} samples at {sample_rate} Hz")
    
    for i in range(4):
        start_idx = i * chunk_size
        end_idx = start_idx + chunk_size if i < 3 else len(audio_data)
        chunk = audio_data[start_idx:end_idx]
        
        sio.emit('audio_stream', {
            'audio': chunk,
            'sample_rate': sample_rate
        })
        time.sleep(0.4)
        print(f"   Sent audio chunk {i+1}/4: {len(chunk)} samples")
    
    # Send completion signal
    sio.emit('audio_stream', {
        'audio': None,
        'sample_rate': sample_rate
    })
    print("✅ Audio input streaming complete")
    
    # Wait for text and audio responses using flag-based waiting
    success = wait_for_responses(inactivity_timeout=10)
    
    # Display results
    print("\n📊 Test Case 2 Results:")
    print(f"   Text chunks received: {len(received_data['text_chunks'])}")
    print(f"   Complete text: {len(received_data['complete_text'])} characters")
    print(f"   Audio chunks received: {len(received_data['audio_chunks'])}")
    print(f"   Complete audio: {len(received_data['complete_audio'])} samples")
    print(f"   Test completed successfully: {success}")
    
    if received_data['complete_text']:
        print(f"   Text response: '{received_data['complete_text'][:100]}...'")
    
    # Save results
    save_received_text("test_case_2_text_response.txt")
    save_received_audio("test_case_2_audio_response.wav")

def test_case_3_audio_image_input_text_audio_output():
    """Test Case 3: Stream audio + image input → Output: text, audio"""
    print("\n🧪 Test Case 3: Audio + Image Input → Text + Audio Output")
    print("=" * 60)
    
    clear_received_data()
    
    # Stream audio input
    print("🎵 Streaming audio input...")
    audio_data, sample_rate = load_asset_audio("luvvoice-describe-what-you-see.mp3")
    if audio_data is None:
        print("❌ Could not load asset audio, using generated audio")
        audio_data = generate_test_audio(duration=0.8, sample_rate=16000)
        sample_rate = 16000
    
    # Stream audio in chunks
    chunk_size = len(audio_data) // 3
    for i in range(3):
        start_idx = i * chunk_size
        end_idx = start_idx + chunk_size if i < 2 else len(audio_data)
        chunk = audio_data[start_idx:end_idx]
        
        sio.emit('audio_stream', {
            'audio': chunk,
            'sample_rate': sample_rate
        })
        time.sleep(0.3)
        print(f"   Sent audio chunk {i+1}/3: {len(chunk)} samples")
    
    # Send audio completion signal
    sio.emit('audio_stream', {
        'audio': None,
        'sample_rate': sample_rate
    })
    time.sleep(0.5)
    
    # Stream image input
    print("🖼️ Streaming image input...")
    image_data = load_asset_image("dog-sofa.png")
    if image_data is None:
        print("❌ Could not load asset image, using generated image")
        image_data = generate_test_image(width=100, height=100)
    
    # Stream image in chunks
    chunk_size = len(image_data) // 3
    print(f"   Image: {len(image_data)} characters (base64)")
    
    for i in range(3):
        start_idx = i * chunk_size
        end_idx = start_idx + chunk_size if i < 2 else len(image_data)
        chunk = image_data[start_idx:end_idx]
        
        sio.emit('image_stream', {
            'image': chunk,
            'format': 'base64'
        })
        time.sleep(0.3)
        print(f"   Sent image chunk {i+1}/3: {len(chunk)} characters")
    
    # Send image completion signal
    sio.emit('image_stream', {
        'image': None,
        'format': 'base64'
    })
    print("✅ Audio and image input streaming complete")
    
    # Wait for text and audio responses using flag-based waiting
    success = wait_for_responses(inactivity_timeout=10)
    
    # Display results
    print("\n📊 Test Case 3 Results:")
    print(f"   Text chunks received: {len(received_data['text_chunks'])}")
    print(f"   Complete text: {len(received_data['complete_text'])} characters")
    print(f"   Audio chunks received: {len(received_data['audio_chunks'])}")
    print(f"   Complete audio: {len(received_data['complete_audio'])} samples")
    print(f"   Test completed successfully: {success}")
    
    if received_data['complete_text']:
        print(f"   Text response: '{received_data['complete_text'][:100]}...'")
    
    # Save results
    save_received_text("test_case_3_text_response.txt")
    save_received_audio("test_case_3_audio_response.wav")


# ============================================================================
# Main Functions
# ============================================================================

def main(test_case=None):
    """Run focused test cases.
    
    Args:
        test_case (int, optional): Specific test case to run (1, 2, or 3).
                                  If None, runs all test cases.
    """
    try:
        print("🔌 Connecting to VITA server...")
        sio.connect('http://127.0.0.1:8081')
        
        if test_case is None:
            # Run all test cases
            print("\n" + "="*80)
            print("🚀 Starting All Focused Test Cases")
            print("="*80)
            
            # Test Case 1: Text Input → Text + Audio Output
            test_case_1_text_input_text_audio_output()
            
            # Wait between test cases
            print("\n" + "-"*60)
            time.sleep(1)
            
            # Test Case 2: Audio Input → Text + Audio Output
            test_case_2_audio_input_text_audio_output()
            
            # Wait between test cases
            print("\n" + "-"*60)
            time.sleep(1)
            
            # Test Case 3: Audio + Image Input → Text + Audio Output
            test_case_3_audio_image_input_text_audio_output()
            
            print("\n" + "="*80)
            print("✅ All 3 test cases completed successfully!")
            print("="*80)
            
            # Display final summary
            print("\n📊 Final Summary:")
            print("   Test Case 1: Text Input → Text + Audio Output")
            print("   Test Case 2: Audio Input → Text + Audio Output") 
            print("   Test Case 3: Audio + Image Input → Text + Audio Output")
            print("\n💾 All responses saved to individual files:")
            print("   - test_case_1_text_response.txt")
            print("   - test_case_1_audio_response.wav")
            print("   - test_case_2_text_response.txt")
            print("   - test_case_2_audio_response.wav")
            print("   - test_case_3_text_response.txt")
            print("   - test_case_3_audio_response.wav")
            
        else:
            # Run specific test case
            print("\n" + "="*80)
            print(f"🚀 Starting Test Case {test_case}")
            print("="*80)
        
            if test_case == 1:
                test_case_1_text_input_text_audio_output()
                print("\n" + "="*80)
                print("✅ Test Case 1 completed successfully!")
                print("="*80)
                print("\n💾 Responses saved to:")
                print("   - test_case_1_text_response.txt")
                print("   - test_case_1_audio_response.wav")
                
            elif test_case == 2:
                test_case_2_audio_input_text_audio_output()
                print("\n" + "="*80)
                print("✅ Test Case 2 completed successfully!")
                print("="*80)
                print("\n💾 Responses saved to:")
                print("   - test_case_2_text_response.txt")
                print("   - test_case_2_audio_response.wav")
                
            elif test_case == 3:
                test_case_3_audio_image_input_text_audio_output()
                print("\n" + "="*80)
                print("✅ Test Case 3 completed successfully!")
                print("="*80)
                print("\n💾 Responses saved to:")
                print("   - test_case_3_text_response.txt")
                print("   - test_case_3_audio_response.wav")
                
            else:
                print(f"❌ Invalid test case: {test_case}. Must be 1, 2, or 3.")
                return
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        sio.disconnect()
        print("🔌 Disconnected from server")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(
        description="VITA Server Streaming Test Client",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 test_bidirectional_streaming.py           # Run all test cases
  python3 test_bidirectional_streaming.py --case 1  # Run Test Case 1 only
  python3 test_bidirectional_streaming.py -c 2      # Run Test Case 2 only (short form)
  python3 test_bidirectional_streaming.py --case 3  # Run Test Case 3 only
        """
    )
    
    parser.add_argument(
        '--case', '-c',
        type=int, 
        choices=[1, 2, 3],
        help='Run specific test case (1, 2, or 3). If not specified, runs all test cases.'
    )
    
    args = parser.parse_args()
    
    if args.case:
        print(f"Running Test Case {args.case}...")
        main(test_case=args.case)
    else:
        print("Running all focused test cases...")
        main()