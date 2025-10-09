#!/usr/bin/env python3
"""
Simple test script to send text input to VITA server via SocketIO and play received audio
"""

import socketio
import time
import numpy as np
import soundfile as sf
import threading
from queue import Queue
from datetime import datetime

# Create a SocketIO client
sio = socketio.Client()

# Audio saving setup
audio_queue = Queue()
sample_rate = 24000
audio_chunks = []
audio_chunk = ""

@sio.event
def connect():
    print("✅ Connected to VITA server")

@sio.event
def disconnect():
    print("❌ Disconnected from VITA server")

@sio.event
def multimodal_received(data):
    print(f"📨 Multimodal received acknowledgment: {data}")

@sio.event
def text_response(data):
    print(f"{data['text']}", end='', flush=True)

@sio.event
def text_stream(data):
    if data.get('text') is None:
        print(f"\n✅ Stream complete")
    else:
        print(data['text'], end='', flush=True)

@sio.event
def audio_response(data):
    """Handle audio response from server."""
    global audio_chunks
    global audio_chunk

    audio_chunk = data.get('audio_chunk')
    session_id = data.get('session_id')
    
    if audio_chunk is None:
        # Completion signal
        print(f"\n✅ Audio generation complete for session {session_id}")
        if audio_chunks:
            # Save all collected audio chunks to file
            save_audio_chunks(session_id)
    else:
        # Regular audio chunk
        if isinstance(audio_chunk, list):
            # Convert list back to numpy array
            audio_array = np.array(audio_chunk, dtype=np.float32)
            audio_chunks.append(audio_array)
            # print(f"🔊 Received audio chunk: {len(audio_array)} samples")
        else:
            print(f"⚠️ Unexpected audio chunk type: {type(audio_chunk)}")

@sio.event
def error(data):
    print(f"❌ Error: {data}")

def save_audio_chunks(session_id):
    """Save all collected audio chunks to a file."""
    global audio_chunks
    
    if not audio_chunks:
        return
    
    try:
        # Combine all audio chunks
        combined_audio = np.concatenate(audio_chunks)
        
        # Create filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"./waves/client_audio_{session_id}_{timestamp}.wav"
        
        # Save audio file
        sf.write(filename, combined_audio, sample_rate, format="WAV", subtype="FLOAT")
        
        print(f"💾 Audio saved to {filename} ({len(combined_audio)} samples, {len(combined_audio)/sample_rate:.2f}s)")
        
    except Exception as e:
        print(f"❌ Error saving audio: {e}")
    finally:
        audio_chunks = []  # Clear chunks after saving

def main():
    global audio_chunk

    try:
        # Connect to the server
        sio.connect('http://127.0.0.1:8081')
        
        # Send a test text message using multimodal structure
        test_message = "Hello, this is a test of the TTS system. How are you today?"
        print(f"📤 Sending text: {test_message}")
        sio.emit('multimodal', test_message)
        
        # Wait for response and audio generation
        while audio_chunk is not None:
            time.sleep(1)
        time.sleep(2)

    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        sio.disconnect()

if __name__ == "__main__":
    main()
