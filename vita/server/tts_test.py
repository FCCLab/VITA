#!/usr/bin/env python3
"""
Test script for the StreamingTTS class.
Tests streaming TTS functionality with word-by-word input and real-time audio output.
"""

import sys
import os
import logging
import time
import threading
import multiprocessing as mp
import numpy as np
import soundfile as sf
import argparse
from datetime import datetime

# Add the server directory to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from tts import StreamingTTS

def test_streaming_tts():
    """Test the streaming TTS functionality."""
    print("🧪 Testing Streaming TTS...")
    
    # Set up logging
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)
    
    # Create queues
    audio_output_queue = mp.Queue()
    text_input_queue = mp.Queue()
    
    # Create streaming TTS instance
    tts = StreamingTTS(audio_output_queue=audio_output_queue, text_input_queue=text_input_queue)
    
    # Start streaming
    if not tts.start_streaming():
        print("❌ Failed to start streaming")
        return False
    
    try:
        # Test sentence-by-sentence streaming
        sentences = [
            "[woof] Hello, this is a voice test.",
            "[woof] We are testing streaming audio generation.",
            "[woof] Each sentence should be processed separately.",
            "[woof] This provides better context for speech synthesis."
        ]
        
        # Start audio output thread
        audio_chunks = []
        audio_chunk = None
        session_id = "test_session"
        
        def audio_output_worker():
            """Worker thread that receives and processes audio chunks."""
            nonlocal audio_chunks
            nonlocal audio_chunk

            while tts.is_active():
                try:
                    audio_response = audio_output_queue.get(timeout=1.0)
                    if audio_response:
                        # Handle the response format: {"type": "audio", "session_id": "...", "audio_data": {...}}
                        audio_data = audio_response.get("audio_data", {})
                        audio_chunk = audio_data.get("audio_chunk")
                        
                        if audio_chunk is None:
                            print(f"✅ Audio generation complete for {session_id}")
                            break  # Exit the loop when generation is complete
                        else:
                            audio_chunks.append(audio_chunk)
                            print(f"🔊 Received audio chunk: {len(audio_chunk)} samples")
                except:
                    # No audio data available, continue
                    continue
        
        audio_thread = threading.Thread(target=audio_output_worker)
        audio_thread.start()
        
        # Stream sentences one by one
        print("📤 Streaming sentences...")
        for i, sentence in enumerate(sentences):
            print(f"   Sentence {i+1}: '{sentence}'")
            tts.add_text(sentence, session_id)
            time.sleep(2)  # Longer delay for sentence-by-sentence processing

        # Wait for audio processing to complete
        print("⏳ Waiting for audio processing to complete...")
        max_wait_time = 30  # Maximum wait time in seconds
        wait_time = 0
        while tts.is_active() and wait_time < max_wait_time:
            time.sleep(1)
            wait_time += 1
            if wait_time % 5 == 0:
                print(f"   Still processing... ({wait_time}s elapsed)")
        
        # Stop streaming
        tts.stop_streaming()
        audio_thread.join(timeout=5)
        
        if wait_time >= max_wait_time:
            print("⚠️ Audio processing timed out")
        
        # Save collected audio chunks to logs directory
        if audio_chunks:
            try:
                combined_audio = np.concatenate(audio_chunks)
                
                # Create timestamp for filename
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                
                # Save to logs/client directory following existing pattern
                logs_dir = "logs/client"
                os.makedirs(logs_dir, exist_ok=True)
                audio_filename = f"{timestamp}_tts_test_audio_response.wav"
                audio_path = os.path.join(logs_dir, audio_filename)
                
                # Save audio file with error handling
                sf.write(audio_path, combined_audio, 24000, format="WAV", subtype="FLOAT")
                print(f"💾 Saved combined audio: {len(combined_audio)} samples to {audio_path}")
                
                # Calculate audio statistics
                audio_duration = len(combined_audio) / 24000
                audio_size_mb = os.path.getsize(audio_path) / (1024 * 1024)
                
                # Also save test summary as text file
                summary_filename = f"{timestamp}_tts_test_summary.txt"
                summary_path = os.path.join(logs_dir, summary_filename)
                
                with open(summary_path, 'w') as f:
                    f.write("TTS Test Summary\n")
                    f.write("=" * 50 + "\n")
                    f.write(f"Test Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                    f.write(f"Session ID: {session_id}\n")
                    f.write(f"Audio Chunks Received: {len(audio_chunks)}\n")
                    f.write(f"Total Audio Samples: {len(combined_audio)}\n")
                    f.write(f"Audio Duration: {audio_duration:.2f} seconds\n")
                    f.write(f"Sample Rate: 24000 Hz\n")
                    f.write(f"Audio File Size: {audio_size_mb:.2f} MB\n")
                    f.write(f"Audio File: {audio_filename}\n")
                    f.write(f"Processing Time: {wait_time} seconds\n")
                    f.write("\nTest Sentences:\n")
                    for i, sentence in enumerate(sentences, 1):
                        f.write(f"  {i}. {sentence}\n")
                    f.write("\nAudio Chunk Details:\n")
                    for i, chunk in enumerate(audio_chunks):
                        f.write(f"  Chunk {i+1}: {len(chunk)} samples ({len(chunk)/24000:.2f}s)\n")
                    f.write("\nTest Status: PASSED\n")
                
                print(f"📝 Saved test summary to {summary_path}")
                print(f"📊 Audio Statistics: {audio_duration:.2f}s duration, {audio_size_mb:.2f}MB file size")
                
                # Optionally save individual chunks for debugging
                save_individual_chunks = getattr(test_streaming_tts, 'save_individual_chunks', False)
                if save_individual_chunks and len(audio_chunks) > 1:
                    chunks_dir = os.path.join(logs_dir, f"{timestamp}_chunks")
                    os.makedirs(chunks_dir, exist_ok=True)
                    for i, chunk in enumerate(audio_chunks):
                        chunk_filename = f"chunk_{i+1:03d}.wav"
                        chunk_path = os.path.join(chunks_dir, chunk_filename)
                        sf.write(chunk_path, chunk, 24000, format="WAV", subtype="FLOAT")
                    print(f"🔧 Saved {len(audio_chunks)} individual chunks to {chunks_dir}")
                
                return True
                
            except Exception as e:
                print(f"❌ Error saving audio: {e}")
                return False
        else:
            print("❌ No audio chunks received")
            return False
    
    except Exception as e:
        print(f"❌ Error in streaming test: {e}")
        return False


def main():
    """Run all tests."""
    # Parse command line arguments
    parser = argparse.ArgumentParser(description='TTS Test Suite')
    parser.add_argument('--save-chunks', action='store_true', 
                       help='Save individual audio chunks for debugging')
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='Enable verbose logging')
    args = parser.parse_args()
    
    # Set global options
    test_streaming_tts.save_individual_chunks = args.save_chunks
    
    if args.verbose:
        logging.basicConfig(level=logging.DEBUG)
    
    print("🎯 TTS Test Suite")
    print("=" * 50)
    if args.save_chunks:
        print("🔧 Individual chunks will be saved for debugging")
    if args.verbose:
        print("📝 Verbose logging enabled")
    
    tests = [
        ("Streaming TTS", test_streaming_tts),
    ]
    
    results = []
    
    for test_name, test_func in tests:
        print(f"\n🧪 Running {test_name} Test...")
        try:
            result = test_func()
            results.append((test_name, result))
            if result:
                print(f"✅ {test_name} Test PASSED")
            else:
                print(f"❌ {test_name} Test FAILED")
        except Exception as e:
            print(f"❌ {test_name} Test ERROR: {e}")
            results.append((test_name, False))
    
    # Summary
    print("\n" + "=" * 50)
    print("📊 Test Results Summary:")
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"   {test_name}: {status}")
    
    print(f"\n🎯 Overall: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed!")
    else:
        print("⚠️ Some tests failed!")
    
    # Save test results to log file
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    logs_dir = "logs"
    os.makedirs(logs_dir, exist_ok=True)
    results_filename = f"{timestamp}_tts_test_results.log"
    results_path = os.path.join(logs_dir, results_filename)
    
    with open(results_path, 'w') as f:
        f.write("TTS Test Suite Results\n")
        f.write("=" * 50 + "\n")
        f.write(f"Test Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"Total Tests: {total}\n")
        f.write(f"Passed: {passed}\n")
        f.write(f"Failed: {total - passed}\n")
        f.write(f"Success Rate: {(passed/total)*100:.1f}%\n\n")
        
        f.write("Individual Test Results:\n")
        for test_name, result in results:
            status = "PASS" if result else "FAIL"
            f.write(f"  {test_name}: {status}\n")
        
        f.write(f"\nOverall Result: {passed}/{total} tests passed\n")
        if passed == total:
            f.write("Status: ALL TESTS PASSED\n")
        else:
            f.write("Status: SOME TESTS FAILED\n")
    
    print(f"📋 Test results saved to {results_path}")

if __name__ == "__main__":
    main()
