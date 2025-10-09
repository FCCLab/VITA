#!/usr/bin/env python3
"""
Test script for multimodal input to VITA server via SocketIO
"""

import socketio
import time

# Create a SocketIO client
sio = socketio.Client()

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
    print(f"🤖 VITA Response: {data['text']}")

@sio.event
def error(data):
    print(f"❌ Error: {data}")

def test_text_only():
    """Test with text only"""
    print("\n🧪 Testing text-only input...")
    test_data = "Hello, can you help me move forward 2 meters?"
    print(f"📤 Sending text: {test_data}")
    sio.emit('multimodal', test_data)

def test_multimodal():
    """Test with multimodal input"""
    print("\n🧪 Testing multimodal input...")
    test_data = {
        "text": "What do you see in this image?",
        "images": ["/workspace/vita/test_image.jpg"],  # Example image path
        "audio": None
    }
    print(f"📤 Sending multimodal data: {test_data}")
    sio.emit('multimodal', test_data)

def test_with_audio():
    """Test with text and audio"""
    print("\n🧪 Testing text + audio input...")
    test_data = {
        "text": "What did I just say?",
        "images": [],
        "audio": "/workspace/vita/test_audio.wav"  # Example audio path
    }
    print(f"📤 Sending multimodal data: {test_data}")
    sio.emit('multimodal', test_data)

def main():
    try:
        # Connect to the server
        sio.connect('http://127.0.0.1:8081')
        
        # Test different input types
        test_text_only()
        time.sleep(5)
        
        test_multimodal()
        time.sleep(5)
        
        test_with_audio()
        time.sleep(5)
        
    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        sio.disconnect()

if __name__ == "__main__":
    main()
