#!/usr/bin/env python3
"""
VITA Streaming TTS Module
Dedicated module for streaming text-to-speech functionality using VoxCPM.
"""

import time
import multiprocessing as mp
from typing import Optional
import numpy as np
import soundfile as sf

# VoxCPM imports
from voxcpm import VoxCPM

# Common logger
from logger import get_logger


class StreamingTTS:
    """Streaming TTS with text input and real-time audio data output."""
    
    def __init__(self, model_name="openbmb/VoxCPM-0.5B", audio_output_queue=None, session_id=None, log_dir=None, debug=False):
        self.model_name = model_name
        self.model = None
        self.is_loaded = False
        self.session_id = session_id
        
        # Setup logging
        self.logger = get_logger('tts')
        self.logger.info("-" * 20)
        self.logger.info("🎵 StreamingTTS starting...")
        
        # Streaming queues (use multiprocessing queues)
        self.text_input_queue = mp.Queue()  # Text input
        self.audio_output_queue = audio_output_queue  # External audio output queue
        
        # Reference voice for consistent speech across all sentences
        self.reference_audio_path = "asset/LJ018-0288.wav"
        self.reference_text = "After this the other conspirators traveled to obtain genuine bills and master the system of the leading houses at home and abroad."  # Very short reference text to minimize repetition
        
        # Control flags
        self.is_streaming = False
        self.stream_process = None
        self.stop_event = mp.Event()  # Event to signal process to stop
        
        # Load model
        self._load_model()
    
    def _load_model(self):
        """Load the VoxCPM model."""
        try:
            self.logger.info(f"🎵 Loading VoxCPM model: {self.model_name}")
            start_time = time.time()
            self.model = VoxCPM.from_pretrained(self.model_name)
            load_time = time.time() - start_time
            self.is_loaded = True
            self.logger.info(f"✅ VoxCPM model loaded successfully in {load_time:.2f}s")
            self.logger.info(f"🎤 Reference voice configured: {self.reference_audio_path}")
            self.logger.info(f"📊 Model configuration: {self.model_name}")
        except Exception as e:
            self.logger.error(f"❌ Error loading VoxCPM model: {e}")
            self.logger.error(f"💡 Stack trace:", exc_info=True)
            self.is_loaded = False
    
    def start_streaming(self):
        """Start the streaming TTS process."""
        if not self.is_loaded:
            self.logger.error("❌ Model not loaded, cannot start streaming")
            return False
        
        if self.is_streaming:
            self.logger.warning("⚠️ Streaming already active")
            return True
        
        self.is_streaming = True
        self.stop_event.clear()
        
        # Start the streaming worker process
        self.stream_process = mp.Process(
            target=self._streaming_worker_process,
            args=(
                self.text_input_queue,
                self.audio_output_queue,
                self.stop_event,
                self.model_name,
                self.reference_audio_path,
                self.reference_text
            )
        )
        self.stream_process.start()
        self.logger.info("🎵 Streaming TTS process started")
        return True
    
    def stop_streaming(self):
        """Stop the streaming TTS process."""
        if not self.is_streaming:
            return
        
        self.is_streaming = False
        self.stop_event.set()
        
        if self.stream_process and self.stream_process.is_alive():
            self.stream_process.join(timeout=5)
            if self.stream_process.is_alive():
                self.logger.warning("⚠️ Forcing process termination")
                self.stream_process.terminate()
                self.stream_process.join()
        
        self.logger.info("🛑 Streaming TTS process stopped")
    
    def add_text(self, text: str, session_id: str = None):
        """Add text to the streaming queue for TTS generation."""
        if not self.is_streaming:
            self.logger.warning("⚠️ Streaming not active, cannot add text")
            return False
        
        text_data = {
            "text": text,
            "session_id": session_id,
            "timestamp": time.time()
        }
        
        self.text_input_queue.put(text_data)
        self.logger.info(f"📝 Added text to streaming queue: {text[:50]}...")
        return True
    
    def get_audio_chunk(self, timeout: float = 0.1) -> Optional[dict]:
        """Get the next audio chunk from the output queue."""
        try:
            return self.audio_output_queue.get(timeout=timeout)
        except:  # Handle both queue.Empty and mp.Queue timeout
            return None
    
    @staticmethod
    def _streaming_worker_process(text_input_queue, audio_output_queue, stop_event, model_name, reference_audio_path, reference_text):
        """Main streaming worker process - processes text input and generates real-time audio data."""
        # Setup logger in the new process
        logger = get_logger('tts')
        logger.info("🔄 Streaming worker process started")
        
        # Load model in the worker process
        try:
            logger.info(f"🎵 Loading VoxCPM model in worker process: {model_name}")
            model = VoxCPM.from_pretrained(model_name)
            logger.info(f"✅ VoxCPM model loaded in worker process")
        except Exception as e:
            logger.error(f"❌ Error loading model in worker process: {e}", exc_info=True)
            return
        
        while not stop_event.is_set():
            try:
                # Get text from input queue
                input_data = text_input_queue.get(timeout=0.1)
                
                # Process text input
                if "text" in input_data:
                    text = input_data["text"]
                    session_id = input_data.get("session_id")
     
                    # Generate audio
                    StreamingTTS._generate_audio_in_process(
                        model, text, session_id, audio_output_queue,
                        reference_audio_path, reference_text, logger
                    )
                
            except Exception:
                # Queue timeout, continue waiting
                continue
        
        logger.info("🔄 Streaming worker process stopped")
    
    @staticmethod
    def _generate_audio_in_process(model, text, session_id, audio_output_queue, reference_audio_path, reference_text, logger):
        """Generate audio for the given text and stream it in real-time."""
        if not text.strip():
            return
        
        logger.info(f"🎤 Generating audio for session {session_id}: '{text}'")
        
        try:
            # Use streaming mode for sentence-by-sentence generation with consistent voice and slower speech
            generation_start = time.time()
            audio_stream = model.generate_streaming(
                text=text,
                prompt_wav_path=reference_audio_path,  # Reference audio for consistent voice
                prompt_text=reference_text,  # Reference text matching the audio
                # cfg_value=3.0,  # Balanced guidance for streaming
                inference_timesteps=50,  # Slower generation for more deliberate speech
                # normalize=True,  # Text normalization
                # denoise=True  # Audio denoising
            )
            
            # Stream audio chunks in real-time as they're generated
            chunk_count = 0
            for audio_chunk in audio_stream:
                # Send each audio chunk immediately for real-time playback
                audio_data = {
                    "audio_chunk": audio_chunk,  # Raw audio chunk for immediate playback
                    "audio_sample_rate": 24000,
                    "timestamp": time.time()
                }
                
                # Put audio response in the external queue format
                audio_response = {
                    "type": "audio",
                    "session_id": session_id,
                    "audio_data": audio_data
                }
                try:
                    audio_output_queue.put(audio_response)
                    chunk_count += 1
                except (EOFError, BrokenPipeError, ConnectionResetError) as e:
                    logger.warning(f"⚠️ Queue connection broken for session {session_id}: {e}")
                    logger.info(f"🛑 Stopping audio generation for session {session_id} due to broken connection")
                    break
            
            # Audio generation complete - no completion signal sent
            # Client will detect completion via inactivity timeout
            total_time = time.time() - generation_start
            logger.info(f"✅ Audio generation complete {session_id}: Generated {chunk_count} audio chunks in {total_time:.2f}s ({chunk_count/total_time:.1f} chunks/s)")
            
        except Exception as e:
            logger.error(f"❌ Error generating audio for session {session_id}: {e}", exc_info=True)
            # Error occurred - no completion signal sent
            # Client will detect completion via timeout or lack of data
    
    def is_model_loaded(self) -> bool:
        """Check if the TTS model is loaded."""
        return self.is_loaded
    
    def is_active(self) -> bool:
        """Check if streaming is currently active."""
        return self.is_streaming
    
    def get_queue_status(self) -> dict:
        """Get current queue status."""
        return {
            "text_input_queue_size": self.text_input_queue.qsize(),
            "audio_output_queue_size": self.audio_output_queue.qsize() if self.audio_output_queue else 0,
            "is_streaming": self.is_streaming,
            "is_loaded": self.is_loaded,
            "session_id": self.session_id
        }


# Factory function for creating TTS instances
def create_tts(model_name: str = "openbmb/VoxCPM-0.5B", logger=None):
    """Factory function to create streaming TTS instances."""
    return StreamingTTS(model_name, logger)
