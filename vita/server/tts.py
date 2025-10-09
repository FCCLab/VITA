#!/usr/bin/env python3
"""
VITA Streaming TTS Module
Dedicated module for streaming text-to-speech functionality using VoxCPM.
"""

import time
import threading
import queue
import logging
from typing import Optional
import numpy as np
import soundfile as sf

# VoxCPM imports
from voxcpm import VoxCPM


class StreamingTTS:
    """Streaming TTS with text input and real-time audio data output."""
    
    def __init__(self, model_name="openbmb/VoxCPM-0.5B", audio_output_queue=None, session_id=None, log_dir=None, debug=False, logger=None):
        self.model_name = model_name
        self.model = None
        self.is_loaded = False
        self.session_id = session_id
        
        # Setup logging
        self.logger = self._setup_logging(log_dir or './logs', debug) if logger is None else logger
        self.logger.info("-" * 20)
        self.logger.info("🎵 StreamingTTS starting...")
        
        # Streaming queues
        self.text_input_queue = queue.Queue()  # Text input
        self.audio_output_queue = audio_output_queue  # External audio output queue
        
        # Reference voice for consistent speech across all sentences
        self.reference_audio_path = "/workspace/vita/server/LJ018-0288.wav"
        self.reference_text = "After this the other conspirators traveled to obtain genuine bills and master the system of the leading houses at home and abroad."  # Very short reference text to minimize repetition
        
        # Control flags
        self.is_streaming = False
        self.stream_thread = None
        
        # Session tracking for timeout-based completion
        self.session_last_activity = {}  # session_id -> timestamp
        self.completion_timeout = 10.0  # 10 second timeout
        
        # Load model
        self._load_model()
    
    def _setup_logging(self, log_dir: str, debug: bool = False) -> logging.Logger:
        """Set up logging for StreamingTTS."""
        import os
        os.makedirs(log_dir, exist_ok=True)
        
        logger = logging.getLogger('vita_tts')
        logger.setLevel(logging.DEBUG if debug else logging.INFO)
        
        # Remove existing handlers
        for handler in logger.handlers[:]:
            logger.removeHandler(handler)
        
        # File handler
        log_file = os.path.join(log_dir, 'vita_tts.log')
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(logging.DEBUG if debug else logging.INFO)
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        
        # Formatter
        formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)
        
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
        
        return logger
    
    def _load_model(self):
        """Load the VoxCPM model."""
        try:
            self.logger.info(f"🎵 Loading VoxCPM model: {self.model_name}")
            self.model = VoxCPM.from_pretrained(self.model_name)
            self.is_loaded = True
            self.logger.info("✅ VoxCPM model loaded successfully")
            self.logger.info(f"🎤 Reference voice configured: {self.reference_audio_path}")
        except Exception as e:
            self.logger.error(f"❌ Error loading VoxCPM model: {e}")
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
        self.stream_thread = threading.Thread(target=self._streaming_worker)
        self.stream_thread.start()
        self.logger.info("🎵 Streaming TTS started")
        return True
    
    def stop_streaming(self):
        """Stop the streaming TTS process."""
        if not self.is_streaming:
            return
        
        self.is_streaming = False
        if self.stream_thread:
            self.stream_thread.join()
        self.logger.info("🛑 Streaming TTS stopped")
    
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
        except queue.Empty:
            return None
    
    def _streaming_worker(self):
        """Main streaming worker thread - processes text input and generates real-time audio data."""
        self.logger.info("🔄 Streaming worker started")
        
        while self.is_streaming:
            try:
                # Get text from input queue
                input_data = self.text_input_queue.get(timeout=0.1)
                
                # Process text input
                if "text" in input_data:
                    text = input_data["text"]
                    session_id = input_data.get("session_id")
                    
                    # Update last activity time for this session
                    self.session_last_activity[session_id] = time.time()
                    
                    self._generate_audio_for_text(text, session_id)
                
            except queue.Empty:
                # No input available, check for timeout-based completion
                self._check_timeout_completion()
                continue
            except Exception as e:
                self.logger.error(f"❌ Error in streaming worker: {e}")
                break
        
        self.logger.info("🔄 Streaming worker stopped")
    
    def _check_timeout_completion(self):
        """Check for sessions that have timed out and send completion signals."""
        current_time = time.time()
        timed_out_sessions = []
        
        for session_id, last_activity in self.session_last_activity.items():
            if current_time - last_activity > self.completion_timeout:
                timed_out_sessions.append(session_id)
        
        # Send completion signals for timed out sessions
        for session_id in timed_out_sessions:
            self._send_completion_signal(session_id)
            del self.session_last_activity[session_id]
    
    def _send_completion_signal(self, session_id: str):
        """Send completion signal for a session."""
        completion_data = {
            "audio_chunk": None,
            "sample_rate": 24000,
            "timestamp": time.time()
        }
        
        completion_response = {
            "type": "audio",
            "session_id": session_id,
            "audio_data": completion_data
        }
        self.audio_output_queue.put(completion_response)
        self.logger.info(f"⏰ Sent timeout-based completion signal for session {session_id}")
    
    def _generate_audio_for_text(self, text: str, session_id: str):
        """Generate audio for the given text and stream it in real-time."""
        if not text.strip():
            return
        
        self.logger.info(f"🎤 Generating audio for session {session_id}: '{text[:50]}...'")
        
        try:
            # Use streaming mode for sentence-by-sentence generation with consistent voice and slower speech
            self.logger.info("🎵 Generating streaming audio (sentence-by-sentence mode with consistent voice and slower speech)...")
            
            audio_stream = self.model.generate_streaming(
                text=text,
                prompt_wav_path=self.reference_audio_path,  # Reference audio for consistent voice
                prompt_text=self.reference_text,  # Reference text matching the audio
                # cfg_value=3.0,  # Balanced guidance for streaming
                inference_timesteps=50,  # Slower generation for more deliberate speech
                # normalize=True,  # Text normalization
                # denoise=True  # Audio denoising
            )
            
            # Stream audio chunks in real-time as they're generated
            for audio_chunk in audio_stream:
                if not self.is_streaming:
                    break
                
                # Send each audio chunk immediately for real-time playback
                audio_data = {
                    "audio_chunk": audio_chunk,  # Raw audio chunk for immediate playback
                    "sample_rate": 24000,
                    "timestamp": time.time()
                }
                
                # Put audio response in the external queue format
                audio_response = {
                    "type": "audio",
                    "session_id": session_id,
                    "audio_data": audio_data
                }
                self.audio_output_queue.put(audio_response)
                self.logger.info(f"🔊 Streamed audio chunk: {len(audio_chunk)} samples for session {session_id}")
                
                # Update last activity time for this session
                self.session_last_activity[session_id] = time.time()
            
            # Log completion (completion signal will be sent by timeout mechanism)
            self.logger.info(f"✅ Audio generation complete for session {session_id}")
            
        except Exception as e:
            self.logger.error(f"❌ Error generating audio: {e}")
            # Send error signal
            error_data = {
                "audio_chunk": None,
                "sample_rate": 24000,
                "timestamp": time.time(),
                "error": str(e)
            }
            
            # Put error response in the external queue format
            error_response = {
                "type": "audio",
                "session_id": session_id,
                "audio_data": error_data
            }
            self.audio_output_queue.put(error_response)
    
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
