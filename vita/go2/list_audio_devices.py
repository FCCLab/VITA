#!/usr/bin/env python3
"""
Simple script to list all available audio devices
"""

import sys
import os

# Add the go2_app directory to the path so we can import from go2_app
sys.path.insert(0, '/home/unitree/vlaa')

try:
    from go2_app.audio import list_available_devices, list_available_speakers
    print("🎵 ===== AUDIO DEVICE LISTING =====")
    print()
    
    # List input devices
    print("🎤 INPUT DEVICES:")
    print("-" * 30)
    input_devices = list_available_devices()
    print()
    
    # List output devices
    print("🔊 OUTPUT DEVICES:")
    print("-" * 30)
    output_devices = list_available_speakers()
    print()
    
    # Summary
    print("📊 SUMMARY:")
    print(f"  Input devices: {len(input_devices)}")
    print(f"  Output devices: {len(output_devices)}")
    
except ImportError as e:
    print(f"❌ Error importing go2_app.audio: {e}")
    print("Trying direct PyAudio listing...")
    
    try:
        import pyaudio
        
        p = pyaudio.PyAudio()
        
        print("🎵 ===== DIRECT PYAUDIO DEVICE LISTING =====")
        print()
        
        print("🎤 INPUT DEVICES:")
        print("-" * 30)
        input_count = 0
        for i in range(p.get_device_count()):
            info = p.get_device_info_by_index(i)
            if info['maxInputChannels'] > 0:
                input_count += 1
                print(f"  Device {i}: {info['name']}")
                print(f"    Channels: {info['maxInputChannels']}, Rate: {info['defaultSampleRate']}")
        
        print()
        print("🔊 OUTPUT DEVICES:")
        print("-" * 30)
        output_count = 0
        for i in range(p.get_device_count()):
            info = p.get_device_info_by_index(i)
            if info['maxOutputChannels'] > 0:
                output_count += 1
                print(f"  Device {i}: {info['name']}")
                print(f"    Channels: {info['maxOutputChannels']}, Rate: {info['defaultSampleRate']}")
        
        print()
        print("📊 SUMMARY:")
        print(f"  Input devices: {input_count}")
        print(f"  Output devices: {output_count}")
        
        p.terminate()
        
    except ImportError:
        print("❌ PyAudio not available. Please install it with: pip install pyaudio")
    except Exception as e:
        print(f"❌ Error listing devices: {e}")

if __name__ == "__main__":
    print("Run this script with: python3 list_audio_devices.py")
