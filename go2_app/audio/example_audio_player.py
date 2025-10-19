#!/usr/bin/env python3
"""
Audio Player Test Cases - Two test cases for unified AudioPlayer functionality

Test Cases:
1. Test AudioPlayer with 1 sine wave for 5s
2. Test AudioPlayer with wav file

Note: AudioPlayer now uses RingBuffer internally, so no separate RingBufferAudioPlayer is needed.
"""

import sys
import os
import time
import numpy as np
import wave
import argparse
import random

# Add the parent directory to Python path to import from audio module
sys.path.append('/home/unitree/vlaa')

# Import audio functionality
from go2_app.audio import (
    AudioPlayer,
    AudioRecorder,
    SAMPLE_RATE,
    CHUNK_SIZE,
    OUTPUT_DEVICE_NAME,
    list_audio_devices,
    resample_audio,
    get_class_logger
)

def generate_test_tone(frequency=1000, duration=1.0, sample_rate=SAMPLE_RATE, amplitude=0.5):
    """Generate a test tone for audio playback."""
    t = np.linspace(0, duration, int(sample_rate * duration), False)
    audio_data = amplitude * np.sin(2 * np.pi * frequency * t)
    return audio_data.tolist()


def load_wav_file(wav_path):
    """Load and convert WAV file to audio data list."""
    try:
        with wave.open(wav_path, 'rb') as wav_file:
            frames = wav_file.readframes(wav_file.getnframes())
            sample_rate = wav_file.getframerate()
            channels = wav_file.getnchannels()
            sample_width = wav_file.getsampwidth()
            
            print(f"   Sample rate: {sample_rate}Hz")
            print(f"   Channels: {channels}")
            print(f"   Sample width: {sample_width} bytes")
            print(f"   Duration: {wav_file.getnframes() / sample_rate:.2f} seconds")
            
            # Convert to numpy array
            if sample_width == 2:  # 16-bit
                audio_data = np.frombuffer(frames, dtype=np.int16)
            else:
                audio_data = np.frombuffer(frames, dtype=np.int8)
            
            # Convert to float32 and normalize
            audio_float = audio_data.astype(np.float32) / 32767.0
            
            return audio_float.tolist()
    except Exception as e:
        print(f"❌ Error loading WAV file: {e}")
        return None


def test_case_1_audioplayer_sine_wave():
    """Test Case 1: Test AudioPlayer with 1 sine wave for 5s."""
    print("\n" + "="*60)
    print("🧪 Test Case 1: AudioPlayer with 1 sine wave for 5s")
    print("="*60)
    
    try:
        # Create audio player
        player = AudioPlayer()
        print(f"✅ Created AudioPlayer with device: {OUTPUT_DEVICE_NAME}")
        
        # Generate 5-second sine wave at 440Hz
        frequency = 440
        duration = 5.0
        print(f"🔊 Playing {frequency}Hz sine wave for {duration}s...")
        
        audio_data = generate_test_tone(frequency, duration)
        player.play_audio(audio_data)
        
        # Wait for playback to complete
        print("⏳ Waiting for playback to complete...")
        time.sleep(duration + 0.5)  # Wait for audio duration plus buffer time
        
        # Clean up
        player.close()
        print("✅ Test Case 1 completed!")
        
    except Exception as e:
        print(f"❌ Error in Test Case 1: {e}")
        import traceback
        traceback.print_exc()


def test_case_2_audioplayer_wav_file():
    """Test Case 2: Test AudioPlayer with wav file."""
    print("\n" + "="*60)
    print("🧪 Test Case 2: AudioPlayer with wav file")
    print("="*60)
    
    # Check if there's a test WAV file available
    test_wav_path = "/home/unitree/vlaa/vita/server/logs/client/20251011_140926_test_case_1_audio_response.wav"
    
    if os.path.exists(test_wav_path):
        try:
            print(f"📁 Loading WAV file: {test_wav_path}")
            
            # Load WAV file
            audio_data = load_wav_file(test_wav_path)
            if audio_data is None:
                return
            
            # Play audio with AudioPlayer
            print("🔊 Playing WAV file with AudioPlayer...")
            player = AudioPlayer()
            
            estimated_duration = len(audio_data) / SAMPLE_RATE

            start_time = time.time()
            number_of_chunks = 100
            # Play audio in number_of_chunks chunks
            chunk_size = len(audio_data) // number_of_chunks
            for i in range(number_of_chunks):
                start_idx = i * chunk_size
                end_idx = start_idx + chunk_size if i < number_of_chunks - 1 else len(audio_data)
                chunk = audio_data[start_idx:end_idx]
                print(f"🔊 Playing chunk {i+1}/{number_of_chunks} ({len(chunk)} samples)...")
                player.play_audio(chunk)
                random_sleep = random.uniform(0.1, 0.5)
                time.sleep(random_sleep)

            end_time = time.time()
            print(f"🔊 Playback time: {end_time - start_time:.2f} seconds")
            
            # Wait for playback to complete
            time_to_wait = estimated_duration - (end_time - start_time) + 2
            print(f"⏳ Waiting for playback to complete... {time_to_wait:.2f} seconds")
            time.sleep(time_to_wait)  # Wait for audio buffer to clear
            
            # Clean up
            player.close()
            print("✅ Test Case 2 completed!")
            
        except Exception as e:
            print(f"❌ Error in Test Case 2: {e}")
            import traceback
            traceback.print_exc()
    else:
        print(f"⚠️ Test WAV file not found: {test_wav_path}")
        print("💡 You can use any WAV file by updating the path in this test case")



def main():
    """Run audio player test cases with command line argument support."""
    parser = argparse.ArgumentParser(description='Audio Player Test Cases')
    parser.add_argument('-t', '--tests', type=str, default='all',
                       help='Comma-separated list of test numbers to run (1-2) or "all"')
    
    args = parser.parse_args()
    
    # Define available test cases
    test_cases = {
        1: ("AudioPlayer with 1 sine wave for 5s", test_case_1_audioplayer_sine_wave),
        2: ("AudioPlayer with wav file", test_case_2_audioplayer_wav_file),
    }
    
    print("🧪 Audio Player Test Cases")
    print("="*60)
    print("Available test cases:")
    for num, (name, _) in test_cases.items():
        print(f"  {num}: {name}")
    print("="*60)
    
    # Parse test selection
    if args.tests.lower() == 'all':
        selected_tests = list(test_cases.keys())
    else:
        try:
            selected_tests = [int(x.strip()) for x in args.tests.split(',')]
            # Validate test numbers
            for test_num in selected_tests:
                if test_num not in test_cases:
                    print(f"❌ Invalid test number: {test_num}")
                    print(f"Valid test numbers: {list(test_cases.keys())}")
                    return
        except ValueError:
            print("❌ Invalid test format. Use comma-separated numbers (e.g., '1,2,3') or 'all'")
            return
    
    print(f"🔧 Running test cases: {[test_cases[num][0] for num in selected_tests]}")
    print("="*60)
    
    # Run selected test cases
    try:
        for test_num in selected_tests:
            test_name, test_func = test_cases[test_num]
            print(f"\n🧪 Running Test Case {test_num}: {test_name}")
            test_func()
        
        print("\n" + "="*60)
        print("🎉 Selected test cases completed successfully!")
        print("="*60)
        
    except KeyboardInterrupt:
        print("\n⏹️ Test cases interrupted by user")
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
