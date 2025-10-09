#!/usr/bin/env python3
"""
Simple test script to send text input to VITA server via SocketIO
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
def text_stream(data):
    if data.get('text') is None:
        print(f"\n✅ Stream complete")
    else:
        print(data['text'], end='', flush=True)

@sio.event
def error(data):
    print(f"❌ Error: {data}")

def main():
    try:
        # Connect to the server
        sio.connect('http://127.0.0.1:8081')
        
        # Send a test text message using multimodal structure
        test_message = "Who are you?"
        print(f"📤 Sending text: {test_message}")
        sio.emit('multimodal', test_message)
        
        # Wait for response
        time.sleep(20)
        
    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        sio.disconnect()

if __name__ == "__main__":
    main()
