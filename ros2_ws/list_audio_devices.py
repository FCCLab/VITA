#!/usr/bin/env python3

import pyaudio
import sys

def list_audio_devices():
    """List all available audio devices with their capabilities."""
    
    p = pyaudio.PyAudio()
    
    print("=" * 80)
    print("AUDIO DEVICES LIST")
    print("=" * 80)
    
    # Get default devices
    try:
        default_input = p.get_default_input_device_info()
        default_output = p.get_default_output_device_info()
        print(f"Default Input Device:  {default_input['index']} - {default_input['name']}")
        print(f"Default Output Device: {default_output['index']} - {default_output['name']}")
        print()
    except Exception as e:
        print(f"Error getting default devices: {e}")
        print()
    
    # List all devices
    device_count = p.get_device_count()
    print(f"Total devices found: {device_count}")
    print()
    
    print("INPUT DEVICES:")
    print("-" * 80)
    for i in range(device_count):
        try:
            info = p.get_device_info_by_index(i)
            if info['maxInputChannels'] > 0:
                print(f"  Device {i:2d}: {info['name']}")
                print(f"    Channels: {info['maxInputChannels']}, Rate: {info['defaultSampleRate']:.0f}Hz")
                print(f"    Host API: {info['hostApi']}")
                print()
        except Exception as e:
            print(f"  Device {i:2d}: Error - {e}")
    
    print("OUTPUT DEVICES:")
    print("-" * 80)
    for i in range(device_count):
        try:
            info = p.get_device_info_by_index(i)
            if info['maxOutputChannels'] > 0:
                print(f"  Device {i:2d}: {info['name']}")
                print(f"    Channels: {info['maxOutputChannels']}, Rate: {info['defaultSampleRate']:.0f}Hz")
                print(f"    Host API: {info['hostApi']}")
                print()
        except Exception as e:
            print(f"  Device {i:2d}: Error - {e}")
    
    print("MONO OUTPUT CAPABLE DEVICES (1 channel):")
    print("-" * 80)
    for i in range(device_count):
        try:
            info = p.get_device_info_by_index(i)
            if info['maxOutputChannels'] >= 1:
                # Test if device supports mono output
                try:
                    test_stream = p.open(
                        format=pyaudio.paInt16,
                        channels=1,
                        rate=16000,
                        output=True,
                        output_device_index=i,
                    )
                    test_stream.close()
                    print(f"  ✅ Device {i:2d}: {info['name']} - SUPPORTS MONO")
                except Exception as e:
                    print(f"  ❌ Device {i:2d}: {info['name']} - MONO FAILED: {e}")
        except Exception as e:
            print(f"  Device {i:2d}: Error - {e}")
    
    p.terminate()

if __name__ == "__main__":
    list_audio_devices()
