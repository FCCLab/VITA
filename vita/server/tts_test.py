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
import queue
import numpy as np
import soundfile as sf

# Add the server directory to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from tts import StreamingTTS, create_tts

def test_streaming_tts():
    """Test the streaming TTS functionality."""
    print("🧪 Testing Streaming TTS...")
    
    # Set up logging
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)
    
    # Create audio output queue
    audio_output_queue = queue.Queue()
    
    # Create streaming TTS instance
    tts = StreamingTTS(audio_output_queue=audio_output_queue, logger=logger)
    
    if not tts.is_model_loaded():
        print("❌ Streaming TTS model failed to load")
        return False
    
    # Start streaming
    if not tts.start_streaming():
        print("❌ Failed to start streaming")
        return False
    
    try:
        # Test sentence-by-sentence streaming
        sentences = [
            "Hello, this is a voice test.",
            "We are testing streaming audio generation.",
            "Each sentence should be processed separately.",
            "This provides better context for speech synthesis."
        ]
        
        # Start audio output thread
        audio_chunks = []
        audio_chunk = ""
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
                        else:
                            audio_chunks.append(audio_chunk)
                            print(f"🔊 Received audio chunk: {len(audio_chunk)} samples")
                except queue.Empty:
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

        # Wait for processing
        while audio_chunk is not None:
            time.sleep(1)
        
        # Stop streaming
        tts.stop_streaming()
        audio_thread.join()
        
        # Save collected audio chunks to waves directory
        if audio_chunks:
            combined_audio = np.concatenate(audio_chunks)
            waves_dir = "waves"
            os.makedirs(waves_dir, exist_ok=True)
            full_path = os.path.join(waves_dir, "test_streaming_tts.wav")
            sf.write(full_path, combined_audio, 24000, format="WAV", subtype="FLOAT")
            print(f"💾 Saved combined audio: {len(combined_audio)} samples to {full_path}")
            return True
        else:
            print("❌ No audio chunks received")
            return False
    
    except Exception as e:
        print(f"❌ Error in streaming test: {e}")
        return False


def main():
    """Run all tests."""
    print("🎯 TTS Test Suite")
    print("=" * 50)
    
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

if __name__ == "__main__":
    main()
