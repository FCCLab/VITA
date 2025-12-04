"""
Web server for VITA.
Runs as a separate process and communicates with model manager via queues.
"""

from __future__ import annotations

import json
import time
import os
from typing import Any
from queue import Empty
from datetime import datetime

from flask import Flask, current_app, request
from flask_socketio import SocketIO, emit, disconnect

from logger import get_logger


class VADProcessor:
    """Voice Activity Detection processor using Silero VAD."""
    
    def __init__(self):
        self.logger = get_logger(self.__class__.__name__)
        self.model = None
        self.utils = None
        self._load_vad()
        
    def _load_vad(self):
        """Load Silero VAD model."""
        try:
            import torch
            torch.set_num_threads(1)
            
            # Load Silero VAD model
            self.model, self.utils = torch.hub.load(
                repo_or_dir='snakers4/silero-vad',
                model='silero_vad',
                force_reload=False,
                trust_repo=True
            )
            
            self.logger.info("✅ Silero VAD model loaded successfully")
        except Exception as e:
            import traceback
            self.logger.error(f"❌ Failed to load Silero VAD: {e}")
            self.logger.error(f"📋 VAD loading traceback: {traceback.format_exc()}")
            self.model = None
    
    def detect_speech(self, audio_bytes, audio_audio_sample_rate=16000):
        """
        Detect speech in audio bytes.
        
        Args:
            audio_bytes: Audio data as bytes (int16 PCM)
            audio_audio_sample_rate: Sample rate of the audio
            
        Returns:
            list of speech timestamps, empty list if no speech detected
        """
        if self.model is None:
            return []  # Return empty list when VAD model is not available
        
        try:
            import torch
            import numpy as np
            import torchaudio
            
            # Convert bytes to numpy array
            audio_int16 = np.frombuffer(audio_bytes, dtype=np.int16)
            
            # Convert int16 to float32 (-1.0 to 1.0)
            audio_float = audio_int16.astype(np.float32) / 32768.0
            
            # Convert to torch tensor
            audio_tensor = torch.from_numpy(audio_float).unsqueeze(0)  # Add channel dimension
            
            # Silero VAD only supports 8kHz and 16kHz (or multiples of 16kHz)
            # Resample if needed
            target_audio_sample_rate = 16000
            if audio_audio_sample_rate != target_audio_sample_rate:
                resampler = torchaudio.transforms.Resample(audio_audio_sample_rate, target_audio_sample_rate)
                audio_tensor = resampler(audio_tensor)
                self.logger.info(f"🔄 Resampled audio from {audio_audio_sample_rate}Hz to {target_audio_sample_rate}Hz for VAD")
            
            # Remove channel dimension for VAD
            audio_tensor = audio_tensor.squeeze(0)
            
            # Get speech timestamps
            get_speech_timestamps = self.utils[0]
            speech_timestamps = get_speech_timestamps(
                audio_tensor,
                self.model,
                sampling_rate=target_audio_sample_rate,
                return_seconds=True,
                threshold=0.9,
                min_speech_duration_ms=500,
                min_silence_duration_ms=300,
                speech_pad_ms=300,
            )
            
            return speech_timestamps
            
        except Exception as e:
            import traceback
            self.logger.error(f"❌ VAD detection error: {e}")
            self.logger.error(f"📋 VAD detection traceback: {traceback.format_exc()}")
            return []  # Return empty list instead of dictionary


class VITAServer:
    """Main server class that runs as a separate process."""

    def __init__(self, args, model_input_queue, model_text_output_queue, model_audio_output_queue, model_tool_output_queue, stop_event, log_dir=None):
        self.args = args
        self.model_input_queue = model_input_queue  # Queue to send processed data to model
        self.model_text_output_queue = model_text_output_queue  # Queue to receive text responses from model
        self.model_audio_output_queue = model_audio_output_queue  # Queue to receive audio chunks from model
        self.model_tool_output_queue = model_tool_output_queue  # Queue to receive tool results from model
        self.stop_event = stop_event
        self.app = None
        self.socketio = None
        self.logger = get_logger(self.__class__.__name__)
        
        # Session collections for saving to files
        self.text_sessions = {}  # session_id -> accumulated text
        self.audio_sessions = {}  # session_id -> list of audio chunks
        self.image_sessions = {}  # session_id -> list of images
        
        # Streaming data buffers
        self.text_streams = {}  # session_id -> accumulated text
        self.audio_streams = {}  # session_id -> list of audio chunks
        self.image_streams = {}  # session_id -> list of images
        
        # Response streaming buffers
        self.response_text_streams = {}  # session_id -> accumulated response text
        self.response_audio_streams = {}  # session_id -> list of response audio chunks
        self.response_image_streams = {}  # session_id -> list of response images
        
        # VAD processor
        self.vad = VADProcessor()
        
        # VAD audio buffers for speech detection
        self.vad_buffers = {}  # session_id -> {'audio_data': b'', 'total_duration': 0}
        
        # Thread safety for VAD buffer operations
        import threading
        self.vad_buffer_lock = threading.Lock()
        
        # Track speech activity state per session to detect new VAD starts
        # session_id -> {'speech_active': bool}
        self._speech_states = {}
        
        self.logger.info("-" * 20)
        self.logger.info("🚀 VITAServer process starting...")
        self._setup_server()

    def _setup_server(self):
        """Create Flask app, attach SocketIO, register routes and sockets."""
        self.logger.info("🔧 Setting up Flask app and SocketIO...")
        self.app = Flask(
            __name__,
            template_folder="../templates",
            static_folder="../static",
        )

        # Base config
        self.app.config["SECRET_KEY"] = "vita_secret_key_2024"
        self.app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024

        self.socketio = SocketIO(
            self.app,
            cors_allowed_origins="*",
            async_mode="threading",
            logger=bool(getattr(self.args, "debug", False)),
            engineio_logger=bool(getattr(self.args, "debug", False)),
        )

        self._register_routes()
        self._register_socket_handlers()
        self.logger.info("✅ Flask app and SocketIO setup complete")

    def _process_audio_input(self, audio_bytes: bytes, audio_sample_rate: int, session_id: str) -> dict:
        """Process audio input from Flask and prepare for model queue."""
            # self.logger.info(f"🎵 Processing audio input: {len(audio_bytes)} bytes at {audio_sample_rate}Hz for session {session_id}")
        processed_audio = audio_bytes  # Placeholder for actual processing
        return {
            "type": "audio",
            "session_id": session_id,
            "audio_data": processed_audio,
            "audio_sample_rate": audio_sample_rate,
            "timestamp": time.time(),
        }

    def _drain_queue_for_session(self, q, session_id: str, queue_name: str) -> int:
        """Remove all items for a specific session_id from a multiprocessing queue.

        Returns the number of removed items.
        """
        removed = 0
        kept_items = []
        try:
            while True:
                try:
                    item = q.get_nowait()
                except Empty:
                    break
                except Exception as e:
                    # Some multiprocessing queues can raise OSError/EOFError if closed; stop draining
                    self.logger.warning(f"⚠️ Stop draining {queue_name}: {type(e).__name__}: {e}")
                    break
                if isinstance(item, dict) and item.get("session_id") == session_id:
                    removed += 1
                    continue
                kept_items.append(item)
        finally:
            # Re-queue kept items
            for item in kept_items:
                try:
                    q.put(item)
                except Exception as e:
                    self.logger.warning(f"⚠️ Failed to requeue item into {queue_name}: {e}")
        if removed:
            self.logger.info(f"🧹 Cleared {removed} items from {queue_name} for session {session_id}")
        return removed

    def _drain_queue_all(self, q, queue_name: str) -> int:
        """Remove all items from a multiprocessing queue. Returns number removed."""
        removed = 0
        try:
            while True:
                try:
                    _ = q.get_nowait()
                    removed += 1
                except Empty:
                    break
                except Exception as e:
                    self.logger.warning(f"⚠️ Stop draining {queue_name}: {type(e).__name__}: {e}")
                    break
        except Exception as e:
            self.logger.warning(f"⚠️ Error draining {queue_name}: {e}")
        if removed:
            self.logger.info(f"🧹 Cleared {removed} items from {queue_name} (all sessions)")
        return removed

    def _clear_all_queues_for_session(self, session_id: str) -> None:
        """Clear all server queues related to a session. Best-effort and non-blocking."""
        try:
            removed_input = self._drain_queue_for_session(self.model_input_queue, session_id, "model_input_queue")
            removed_text = self._drain_queue_for_session(self.model_text_output_queue, session_id, "model_text_output_queue")
            removed_audio = self._drain_queue_for_session(self.model_audio_output_queue, session_id, "model_audio_output_queue")
            removed_tool = self._drain_queue_for_session(self.model_tool_output_queue, session_id, "model_tool_output_queue")
            # Also clear model TTS text input queue if available
            removed_tts_text = 0
            if hasattr(self, 'model_tts_text_input_queue') and self.model_tts_text_input_queue is not None:
                removed_tts_text = self._drain_queue_for_session(self.model_tts_text_input_queue, session_id, "model_tts_text_input_queue")
            # Clear in-memory streaming/response buffers for this session
            cleared_buffers = []
            if session_id in self.response_text_streams:
                del self.response_text_streams[session_id]
                cleared_buffers.append('response_text_streams')
            if session_id in self.response_audio_streams:
                del self.response_audio_streams[session_id]
                cleared_buffers.append('response_audio_streams')
            if session_id in self.response_image_streams:
                del self.response_image_streams[session_id]
                cleared_buffers.append('response_image_streams')
            if session_id in self.text_streams:
                del self.text_streams[session_id]
                cleared_buffers.append('text_streams')
            total_removed = removed_input + removed_text + removed_audio + removed_tool
            total_removed += removed_tts_text
            self.logger.info(
                f"🧹 Queue clear summary for {session_id}: "
                f"input={removed_input}, text={removed_text}, audio={removed_audio}, tool={removed_tool}, tts_text={removed_tts_text}, total={total_removed}"
            )
            if cleared_buffers:
                self.logger.info(f"🧹 Cleared in-memory buffers for {session_id}: {cleared_buffers}")
            if total_removed == 0:
                self.logger.info(f"🧹 No queued items to clear for session {session_id}")
        except Exception as e:
            import traceback
            self.logger.error(f"❌ Error clearing queues for session {session_id}: {e}")
            self.logger.error(f"📋 Queue clearing traceback: {traceback.format_exc()}")

    def _clear_current_work(self) -> None:
        """Clear all queues only, preserving all in-memory buffers."""
        try:
            removed_input = self._drain_queue_all(self.model_input_queue, "model_input_queue")
            removed_text = self._drain_queue_all(self.model_text_output_queue, "model_text_output_queue")
            removed_audio = self._drain_queue_all(self.model_audio_output_queue, "model_audio_output_queue")
            removed_tool = self._drain_queue_all(self.model_tool_output_queue, "model_tool_output_queue")
            removed_tts_text = 0
            if hasattr(self, 'model_tts_text_input_queue') and self.model_tts_text_input_queue is not None:
                removed_tts_text = self._drain_queue_all(self.model_tts_text_input_queue, "model_tts_text_input_queue")

            total_removed = removed_input + removed_text + removed_audio + removed_tool + removed_tts_text
            self.logger.info(
                f"🧹 Global queue clear summary: input={removed_input}, text={removed_text}, audio={removed_audio}, "
                f"tool={removed_tool}, tts_text={removed_tts_text}, total={total_removed}"
            )
        except Exception as e:
            import traceback
            self.logger.error(f"❌ Error clearing all queues: {e}")
            self.logger.error(f"📋 Global clear traceback: {traceback.format_exc()}")


    def _process_reset_request(self, session_id: str) -> dict:
            # self.logger.info(f"🔄 Processing reset request for session {session_id}")
        return {"type": "reset_state", "session_id": session_id, "timestamp": time.time()}

    def _process_text_responses(self):
        """Process text responses from model manager in a separate thread."""
        import threading
        thread_name = threading.current_thread().name
        self.logger.info(f"🔄 {thread_name} started processing text responses")
        
        # Track last activity time for each session
        text_last_activity = {}  # session_id -> timestamp
        inactivity_timeout = 10.0  # 10 seconds
        
        while not self.stop_event.is_set():
            try:
                text_response = self.model_text_output_queue.get(timeout=0.1)
                if text_response:
                    session_id = text_response.get("session_id")
                    response_type = text_response.get("type")
                    
                    if response_type == "text" and session_id:
                        text_data = text_response.get("text_data")
                        
                        # Update last activity time for this session
                        text_last_activity[session_id] = time.time()
                        
                        if text_data is not None:
                            # Handle streaming text response
                            self._handle_streaming_text_response(session_id, text_data, False)
                        elif text_data is None and session_id in self.text_sessions:
                            # Completion signal - save and cleanup
                            self._save_text_to_file(session_id, self.text_sessions[session_id])
                            # Clean up session data
                            del self.text_sessions[session_id]
                            self.logger.info(f"✅ Text session {session_id} completed and saved")
                    
                    elif response_type == "tool_result" and session_id:
                        tool_name = text_response.get("tool_name")
                        result = text_response.get("result")
                        self.logger.info(f"🔧 Tool result: {tool_name} -> {result}")
                        self.socketio.emit("tool_result", {
                            "tool_name": tool_name,
                            "result": result,
                            "session_id": session_id
                        }, to=session_id)

                    elif response_type == "tool_error" and session_id:
                        error = text_response.get("error")
                        self.logger.error(f"🔧 Tool error: {error}")
                        self.socketio.emit("tool_error", {
                            "error": error,
                            "session_id": session_id
                        }, to=session_id)
                    
                    elif response_type == "image" and session_id:
                        # Handle image responses from text queue
                        image_data = text_response.get("image_data")
                        self._handle_streaming_image_response(session_id, image_data, False)
                        
            except Empty:
                # Check for inactive sessions and save their text
                current_time = time.time()
                sessions_to_cleanup = []
                
                for session_id, last_time in list(text_last_activity.items()):
                    if current_time - last_time > inactivity_timeout:
                        # Session has been inactive for 10+ seconds
                        if session_id in self.response_text_streams:
                            complete_text = self.response_text_streams[session_id]
                            if complete_text:
                                self.logger.info(f"⏱️ Text inactivity timeout for {session_id} ({len(complete_text)} chars)")
                                self._save_text_to_file(session_id, complete_text)
                                del self.response_text_streams[session_id]
                        
                        sessions_to_cleanup.append(session_id)
                
                # Clean up tracked sessions
                for session_id in sessions_to_cleanup:
                    del text_last_activity[session_id]
                    
            except Exception as e:
                import traceback
                self.logger.error(f"❌ Error processing text response: {e}")
                self.logger.error(f"📋 Text response traceback: {traceback.format_exc()}")
        
        self.logger.info(f"🛑 {thread_name} stopped processing text responses")
    
    def _process_audio_responses(self):
        """Process audio responses from model manager in a separate thread."""
        import threading
        thread_name = threading.current_thread().name
        self.logger.info(f"🔄 {thread_name} started processing audio responses")
        
        # Track last activity time for each session
        audio_last_activity = {}  # session_id -> timestamp
        inactivity_timeout = 10.0  # 10 seconds
        
        while not self.stop_event.is_set():
            try:
                audio_response = self.model_audio_output_queue.get(timeout=0.1)
                if audio_response:
                    session_id = audio_response.get("session_id")
                    response_type = audio_response.get("type")
                    
                    if response_type == "audio" and session_id:
                        audio_data = audio_response.get("audio_data")
                        
                        # Update last activity time for this session
                        audio_last_activity[session_id] = time.time()
                        
                        # Handle streaming audio response (including None for completion)
                        self._handle_streaming_audio_response(session_id, audio_data, False)
                        
            except Empty:
                # Check for inactive sessions and save their audio
                current_time = time.time()
                sessions_to_cleanup = []
                
                for session_id, last_time in list(audio_last_activity.items()):
                    if current_time - last_time > inactivity_timeout:
                        # Session has been inactive for 10+ seconds
                        if session_id in self.response_audio_streams:
                            audio_chunks = self.response_audio_streams[session_id]
                            if audio_chunks:
                                self.logger.info(f"⏱️ Audio inactivity timeout for {session_id} ({len(audio_chunks)} chunks)")
                                self._save_audio_to_file(session_id, audio_chunks)
                                del self.response_audio_streams[session_id]
                        
                        sessions_to_cleanup.append(session_id)
                
                # Clean up tracked sessions
                for session_id in sessions_to_cleanup:
                    del audio_last_activity[session_id]
                    
            except Exception as e:
                import traceback
                self.logger.error(f"❌ Error processing audio response: {e}")
                self.logger.error(f"📋 Audio response traceback: {traceback.format_exc()}")
        
        self.logger.info(f"🛑 {thread_name} stopped processing audio responses")
    
    def _process_tool_responses(self):
        """Process tool commands from model manager in a separate thread."""
        import threading
        thread_name = threading.current_thread().name
        self.logger.info(f"🔄 {thread_name} started processing tool responses")
        
        while not self.stop_event.is_set():
            try:
                tool_message = self.model_tool_output_queue.get(timeout=0.1)
                if tool_message:
                    session_id = tool_message.get("session_id")
                    message_type = tool_message.get("type")
                    
                    if message_type == "robot_command" and session_id:
                        # Send robot command to client
                        command = tool_message.get("command")
                        tool_name = tool_message.get("tool_name")
                        server = tool_message.get("server")
                        message = tool_message.get("message")
                        
                        self.logger.info(f"🤖 Robot command for {session_id}: {message}")
                        self.socketio.emit("robot_command", {
                            "session_id": session_id,
                            "tool_name": tool_name,
                            "server": server,
                            "command": command,
                            "message": message
                        })
                        
            except Empty:
                continue
            except Exception as e:
                import traceback
                self.logger.error(f"❌ Error processing tool message: {e}")
                self.logger.error(f"📋 Tool response traceback: {traceback.format_exc()}")
        
        self.logger.info(f"🛑 {thread_name} stopped processing tool responses")

    def run(self, host: str, port: int, debug: bool = False) -> None:
        self.logger.info(f"🌐 Starting server on {host}:{port}")
        import threading
        import signal
        
        # Set up signal handlers for graceful shutdown
        def signal_handler(signum, frame):
            signal_name = signal.Signals(signum).name
            self.logger.info(f"⚠️ Received signal {signal_name} ({signum}), initiating graceful shutdown...")
            self._shutdown_server()
            exit(0)
        
        # Register signal handlers for common termination signals
        signal.signal(signal.SIGTERM, signal_handler)  # Termination signal
        signal.signal(signal.SIGINT, signal_handler)   # Interrupt signal (Ctrl+C)
        self.logger.info("✅ Signal handlers registered for graceful shutdown")
        
        # Start separate threads for text, audio, and tool processing
        self.text_thread = threading.Thread(target=self._process_text_responses, name="TextResponseThread")
        self.text_thread.daemon = True
        self.text_thread.start()
        self.logger.info("🔄 Text response processing thread started")
        
        self.audio_thread = threading.Thread(target=self._process_audio_responses, name="AudioResponseThread")
        self.audio_thread.daemon = True
        self.audio_thread.start()
        self.logger.info("🔄 Audio response processing thread started")
        
        self.tool_thread = threading.Thread(target=self._process_tool_responses, name="ToolResponseThread")
        self.tool_thread.daemon = True
        self.tool_thread.start()
        self.logger.info("🔄 Tool response processing thread started")
        
        # Start SocketIO server in a dedicated thread
        self.socketio_thread = threading.Thread(
            target=self._run_socketio_server, 
            args=(host, port, debug), 
            name="SocketIOServerThread"
        )
        self.socketio_thread.daemon = True
        self.socketio_thread.start()
        self.logger.info("🔄 SocketIO server thread started")
        
        self.logger.info("🚀 All threads started, main thread now monitoring...")
        self.logger.info("=" * 50)
        self.logger.info("🎯 VITA Server is now running and accepting connections")
        self.logger.info("=" * 50)
        
        # Main thread monitoring loop
        self._monitor_threads()
    
    def _run_socketio_server(self, host: str, port: int, debug: bool):
        """Run SocketIO server in a dedicated thread."""
        try:
            self.logger.info(f"🌐 SocketIO server starting on {host}:{port}")
            self.socketio.run(self.app, host=host, port=port, debug=debug, allow_unsafe_werkzeug=True)
        except Exception as e:
            import traceback
            self.logger.error(f"❌ SocketIO server error: {e}")
            self.logger.error(f"📋 SocketIO server traceback: {traceback.format_exc()}")
    
    def _monitor_threads(self):
        """Main thread monitoring loop for all worker threads."""
        import time
        
        try:
            while not self.stop_event.is_set():
                time.sleep(5)  # Check every 5 seconds
                
                # Check if any critical thread has died
                threads_status = {
                    'text_thread': self.text_thread.is_alive(),
                    'audio_thread': self.audio_thread.is_alive(), 
                    'tool_thread': self.tool_thread.is_alive(),
                    'socketio_thread': self.socketio_thread.is_alive()
                }
                
                dead_threads = [name for name, alive in threads_status.items() if not alive]
                
                if dead_threads:
                    self.logger.error(f"❌ Critical threads died: {dead_threads}")
                    self.logger.error("🛑 Initiating server shutdown due to thread failure")
                    
                    # Log detailed thread information
                    for name, thread in [('text_thread', self.text_thread), ('audio_thread', self.audio_thread), 
                                       ('tool_thread', self.tool_thread), ('socketio_thread', self.socketio_thread)]:
                        if hasattr(thread, 'ident'):
                            self.logger.error(f"📋 Thread {name}: ID={thread.ident}, Alive={thread.is_alive()}")
                    
                    break
                
                # Log thread status every 60 seconds
                if int(time.time()) % 60 == 0:
                    self.logger.info("📊 Thread status check:")
                    for name, alive in threads_status.items():
                        status = "Running" if alive else "Dead"
                        self.logger.info(f"   {name}: {status}")
                        
        except KeyboardInterrupt:
            self.logger.info("⚠️ Server shutdown requested via KeyboardInterrupt")
        except Exception as e:
            import traceback
            self.logger.error(f"❌ Monitor thread error: {e}")
            self.logger.error(f"📋 Monitor traceback: {traceback.format_exc()}")
        finally:
            self.logger.info("🛑 Server shutdown initiated")
            self._shutdown_server()
    
    def _shutdown_server(self):
        """Handle server shutdown and cleanup."""
        import traceback
        self.logger.info("🧹 Starting server shutdown cleanup...")
        self.logger.info(f"📋 Shutdown reason: {traceback.format_exc() if traceback.format_exc().strip() else 'Normal shutdown'}")
        
        # Log active sessions before cleanup
        active_sessions = {
            'text_streams': len(self.text_streams),
            'audio_streams': len(self.audio_streams), 
            'image_streams': len(self.image_streams),
            'text_sessions': len(self.text_sessions),
            'audio_sessions': len(self.audio_sessions),
            'image_sessions': len(self.image_sessions),
            'response_text_streams': len(self.response_text_streams),
            'response_audio_streams': len(self.response_audio_streams),
            'response_image_streams': len(self.response_image_streams),
            'vad_buffers': len(self.vad_buffers)
        }
        
        self.logger.info(f"📊 Active sessions at shutdown: {active_sessions}")
        
        # Clean up all session buffers
        all_sessions = set()
        all_sessions.update(self.text_streams.keys())
        all_sessions.update(self.audio_streams.keys())
        all_sessions.update(self.image_streams.keys())
        all_sessions.update(self.text_sessions.keys())
        all_sessions.update(self.audio_sessions.keys())
        all_sessions.update(self.image_sessions.keys())
        all_sessions.update(self.response_text_streams.keys())
        all_sessions.update(self.response_audio_streams.keys())
        all_sessions.update(self.response_image_streams.keys())
        all_sessions.update(self.vad_buffers.keys())
        
        if all_sessions:
            self.logger.info(f"🧹 Cleaning up {len(all_sessions)} active sessions: {list(all_sessions)}")
            for session_id in all_sessions:
                self._cleanup_session_buffers(session_id)
        else:
            self.logger.info("🧹 No active sessions to clean up")
        
        # Signal stop event
        if hasattr(self, 'stop_event') and self.stop_event:
            self.stop_event.set()
            self.logger.info("🛑 Stop event signaled to background threads")
        
        # Wait for threads to finish gracefully
        threads_to_join = []
        if hasattr(self, 'text_thread'):
            threads_to_join.append(('text_thread', self.text_thread))
        if hasattr(self, 'audio_thread'):
            threads_to_join.append(('audio_thread', self.audio_thread))
        if hasattr(self, 'tool_thread'):
            threads_to_join.append(('tool_thread', self.tool_thread))
        if hasattr(self, 'socketio_thread'):
            threads_to_join.append(('socketio_thread', self.socketio_thread))
        
        for thread_name, thread in threads_to_join:
            if thread.is_alive():
                self.logger.info(f"⏳ Waiting for {thread_name} to finish...")
                thread.join(timeout=5)
                if thread.is_alive():
                    self.logger.warning(f"⚠️ {thread_name} did not finish gracefully")
        
        self.logger.info("✅ Server shutdown cleanup completed")
        self.logger.info("=" * 50)
        self.logger.info("🏁 VITA Server shutdown complete")
        self.logger.info("=" * 50)
        
        # Force flush any remaining log messages
        import sys
        if hasattr(self.logger, 'handlers'):
            for handler in self.logger.handlers:
                handler.flush()
        sys.stdout.flush()
        sys.stderr.flush()
    
    def _save_vad_speech_to_file(self, session_id: str, audio_bytes: bytes, audio_sample_rate: int):
        """Save detected speech to a file in logs/server directory."""
        try:
            import numpy as np
            import soundfile as sf
            from datetime import datetime
            
            # Convert bytes to numpy array
            audio_int16 = np.frombuffer(audio_bytes, dtype=np.int16)
            audio_float = audio_int16.astype(np.float32) / 32768.0
            
            # Create server directory
            server_dir = "logs/server"
            try:
                os.makedirs(server_dir, exist_ok=True)
            except PermissionError:
                server_dir = "server"
                os.makedirs(server_dir, exist_ok=True)
                self.logger.warning(f"⚠️ Could not create logs/server, using {server_dir} instead")
            
            # Generate filename: timestamp_speech_sessionid.wav
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{timestamp}_human_{session_id}.wav"
            filepath = os.path.join(server_dir, filename)
            
            # Save audio file
            sf.write(filepath, audio_float, audio_sample_rate, format="WAV", subtype="FLOAT")
            self.logger.info(f"💾 Speech saved to {filepath} ({len(audio_float)} samples)")
            
            return filename
            
        except Exception as e:
            self.logger.error(f"❌ Error saving speech for session {session_id}: {e}")
            return None
    
    def _save_audio_to_file(self, session_id: str, audio_chunks: list):
        """Save collected audio chunks to a file in logs/server directory."""
        try:
            import numpy as np
            import soundfile as sf
            from datetime import datetime
            
            if not audio_chunks:
                self.logger.warning(f"⚠️ No audio chunks to save for session {session_id}")
                return
            
            # Combine all audio chunks
            combined_audio = np.concatenate(audio_chunks)
            
            # Create server directory if it doesn't exist (try logs/server first, then fallback to server)
            server_dir = "logs/server"
            try:
                os.makedirs(server_dir, exist_ok=True)
            except PermissionError:
                # Fallback to current directory if logs/server is not writable
                server_dir = "server"
                os.makedirs(server_dir, exist_ok=True)
                self.logger.warning(f"⚠️ Could not create logs/server, using {server_dir} instead")
            
            # Generate filename with new format: timestamp_audio_sessionid.wav
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{timestamp}_bot_{session_id}.wav"
            filepath = os.path.join(server_dir, filename)
            
            # Save audio file
            sf.write(filepath, combined_audio, 24000, format="WAV", subtype="FLOAT")
            self.logger.info(f"💾 Audio saved to {filepath} ({len(combined_audio)} samples)")
            
        except Exception as e:
            self.logger.error(f"❌ Error saving audio for session {session_id}: {e}")

    def _save_text_to_file(self, session_id: str, text_data: str):
        """Save collected text to a file in logs/server directory."""
        try:
            from datetime import datetime
            
            if not text_data or not text_data.strip():
                self.logger.warning(f"⚠️ No text data to save for session {session_id}")
                return
            
            # Create server directory if it doesn't exist (try logs/server first, then fallback to server)
            server_dir = "logs/server"
            try:
                os.makedirs(server_dir, exist_ok=True)
            except PermissionError:
                # Fallback to current directory if logs/server is not writable
                server_dir = "server"
                os.makedirs(server_dir, exist_ok=True)
                self.logger.warning(f"⚠️ Could not create logs/server, using {server_dir} instead")
            
            # Generate filename with new format: timestamp_text_sessionid.txt
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{timestamp}_text_{session_id}.txt"
            filepath = os.path.join(server_dir, filename)
            
            # Save text file
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(text_data)
            
            self.logger.info(f"💾 Text saved to {filepath} ({len(text_data)} characters)")
            
        except Exception as e:
            self.logger.error(f"❌ Error saving text for session {session_id}: {e}")

    def _save_images_to_file(self, session_id: str, images: list):
        """Save collected images to files in logs/server directory."""
        try:
            import base64
            from datetime import datetime
            
            if not images:
                self.logger.warning(f"⚠️ No images to save for session {session_id}")
                return
            
            # Create server directory if it doesn't exist (try logs/server first, then fallback to server)
            server_dir = "logs/server"
            try:
                os.makedirs(server_dir, exist_ok=True)
            except PermissionError:
                # Fallback to current directory if logs/server is not writable
                server_dir = "server"
                os.makedirs(server_dir, exist_ok=True)
                self.logger.warning(f"⚠️ Could not create logs/server, using {server_dir} instead")
            
            # Generate timestamp for this session
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            saved_files = []
            for i, image_data in enumerate(images):
                try:
                    # Determine file extension based on image format
                    if isinstance(image_data, str):
                        if image_data.startswith('data:image/'):
                            # Data URL format
                            header, data = image_data.split(',', 1)
                            ext = header.split('/')[1].split(';')[0]
                            image_bytes = base64.b64decode(data)
                        else:
                            # Assume base64 encoded image
                            image_bytes = base64.b64decode(image_data)
                            ext = 'png'  # Default extension
                    else:
                        # Assume binary data
                        image_bytes = image_data
                        ext = 'png'  # Default extension
                    
                    # Generate filename with new format: timestamp_image_sessionid.ext
                    filename = f"{timestamp}_image_{session_id}_{i+1}.{ext}"
                    filepath = os.path.join(server_dir, filename)
                    
                    # Save image file
                    with open(filepath, 'wb') as f:
                        f.write(image_bytes)
                    
                    saved_files.append(filepath)
                    
                except Exception as e:
                    self.logger.error(f"❌ Error saving image {i+1} for session {session_id}: {e}")
            
            self.logger.info(f"💾 {len(saved_files)} images saved for session {session_id}: {saved_files}")
            
        except Exception as e:
            self.logger.error(f"❌ Error saving images for session {session_id}: {e}")

    def _collect_multimodal_data(self, session_id: str, text: str = None, audio: bytes = None, audio_sample_rate: int = None):
        """Collect all available multimodal data for a session and create a multimodal request."""
        try:
            # Get any existing text from text streams
            if text is None and session_id in self.text_streams:
                text = self.text_streams[session_id]
            
            # Get any existing audio from audio streams
            if audio is None and session_id in self.audio_streams:
                audio_chunks = self.audio_streams[session_id]
                if audio_chunks:
                    audio = b''.join([chunk["audio"] for chunk in audio_chunks])
                    audio_sample_rate = audio_chunks[0]["audio_sample_rate"]
            
            # Get any existing images from image streams
            images = None
            if session_id in self.image_streams:
                image_chunks = self.image_streams[session_id]
                if image_chunks:
                    images = [img["image"] for img in image_chunks]
            
            # Create multimodal request
            multimodal_data = {
                "type": "multimodal",
                "session_id": session_id,
                "text": text,
                "images": images,
                "audio": audio,
                "audio_sample_rate": audio_sample_rate,
                "timestamp": time.time(),
            }
            
            # self.logger.info(f"🔄 Collected multimodal data for {session_id}: "
            #                f"text={bool(text)}, images={len(images) if images else 0}, "
            #                f"audio={len(audio) if audio else 0} bytes")
            
            return multimodal_data
            
        except Exception as e:
            self.logger.error(f"❌ Error collecting multimodal data for session {session_id}: {e}")
            # Return minimal multimodal request
            return {
                "type": "multimodal",
                "session_id": session_id,
                "text": text,
                "images": None,
                "audio": audio,
                "audio_sample_rate": audio_sample_rate,
                "timestamp": time.time(),
            }

    def _cleanup_session_buffers(self, session_id: str):
        """Clean up all streaming buffers for a session."""
        try:
            # Clean up text stream
            if session_id in self.text_streams:
                del self.text_streams[session_id]
            # self.logger.info(f"🧹 Cleaned up text stream buffer for {session_id}")
            
            # Clean up audio stream
            if session_id in self.audio_streams:
                del self.audio_streams[session_id]
            # self.logger.info(f"🧹 Cleaned up audio stream buffer for {session_id}")
            
            # Clean up image stream
            if session_id in self.image_streams:
                del self.image_streams[session_id]
            # self.logger.info(f"🧹 Cleaned up image stream buffer for {session_id}")
            
            # Clean up session collections
            if session_id in self.text_sessions:
                del self.text_sessions[session_id]
            # self.logger.info(f"🧹 Cleaned up text session buffer for {session_id}")
            
            if session_id in self.audio_sessions:
                del self.audio_sessions[session_id]
            # self.logger.info(f"🧹 Cleaned up audio session buffer for {session_id}")
            
            if session_id in self.image_sessions:
                del self.image_sessions[session_id]
            # self.logger.info(f"🧹 Cleaned up image session buffer for {session_id}")
            
            # Clean up response streaming buffers
            if session_id in self.response_text_streams:
                del self.response_text_streams[session_id]
            # self.logger.info(f"🧹 Cleaned up response text stream buffer for {session_id}")
            
            if session_id in self.response_audio_streams:
                del self.response_audio_streams[session_id]
            # self.logger.info(f"🧹 Cleaned up response audio stream buffer for {session_id}")
            
            if session_id in self.response_image_streams:
                del self.response_image_streams[session_id]
            # self.logger.info(f"🧹 Cleaned up response image stream buffer for {session_id}")
                
        except Exception as e:
            self.logger.error(f"❌ Error cleaning up buffers for session {session_id}: {e}")

    def _handle_streaming_text_response(self, session_id: str, text_chunk: str, is_complete: bool):
        """Handle streaming text response from model."""
        try:
            # Initialize response text stream buffer if needed
            if session_id not in self.response_text_streams:
                self.response_text_streams[session_id] = ""

            # Accumulate text
            self.response_text_streams[session_id] += text_chunk
            
            # Send streaming chunk
            self.socketio.emit("text_response_stream", {
                "text": text_chunk,
                "session_id": session_id
            }, to=session_id)
            
        except Exception as e:
            self.logger.error(f"❌ Error handling streaming text response: {e}")

    def _handle_streaming_audio_response(self, session_id: str, audio_data: dict, is_complete: bool):
        """Handle streaming audio response from model."""
        try:
            # Initialize response audio stream buffer if needed
            if session_id not in self.response_audio_streams:
                self.response_audio_streams[session_id] = []
            
            # Add audio chunk to buffer
            audio_chunk = audio_data.get("audio_chunk")
            self.response_audio_streams[session_id].append(audio_chunk)
            
            # Send streaming chunk
            audio_chunk_serializable = audio_chunk.tolist() if hasattr(audio_chunk, 'tolist') else audio_chunk
            
            self.socketio.emit("audio_response_stream", {
                "audio": audio_chunk_serializable,
                "session_id": session_id,
                "audio_sample_rate": audio_data.get("audio_sample_rate", 24000)
            }, to=session_id)
                
        except Exception as e:
            self.logger.error(f"❌ Error handling streaming audio response: {e}")

    def _handle_streaming_image_response(self, session_id: str, image_data: str, is_complete: bool):
        """Handle streaming image response from model."""
        try:
            # Initialize response image stream buffer if needed
            if session_id not in self.response_image_streams:
                self.response_image_streams[session_id] = []
            
            # Add image to buffer
            self.response_image_streams[session_id].append(image_data)
            
            # Send streaming chunk
            self.socketio.emit("image_response_stream", {
                "image": image_data,
                "session_id": session_id
            }, to=session_id)
                
        except Exception as e:
            self.logger.error(f"❌ Error handling streaming image response: {e}")

    def _register_routes(self):
        @self.app.route("/")
        def index():
            return "VITA Server is running"

        @self.app.route("/health")
        def health():
            return {"status": "healthy", "model_loaded": True}

        @self.app.route("/streaming_status")
        def streaming_status():
            """Get current streaming status for all sessions."""
            return {
                "active_text_streams": len(self.text_streams),
                "active_audio_streams": len(self.audio_streams),
                "active_image_streams": len(self.image_streams),
                "active_text_sessions": len(self.text_sessions),
                "active_audio_sessions": len(self.audio_sessions),
                "active_image_sessions": len(self.image_sessions),
                "active_response_text_streams": len(self.response_text_streams),
                "active_response_audio_streams": len(self.response_audio_streams),
                "active_response_image_streams": len(self.response_image_streams),
                "sessions": {
                    "text_streams": list(self.text_streams.keys()),
                    "audio_streams": list(self.audio_streams.keys()),
                    "image_streams": list(self.image_streams.keys()),
                    "text_sessions": list(self.text_sessions.keys()),
                    "audio_sessions": list(self.audio_sessions.keys()),
                    "image_sessions": list(self.image_sessions.keys()),
                    "response_text_streams": list(self.response_text_streams.keys()),
                    "response_audio_streams": list(self.response_audio_streams.keys()),
                    "response_image_streams": list(self.response_image_streams.keys())
                }
            }

    def _register_socket_handlers(self):
        @self.socketio.on("connect")
        def handle_connect():
            # Enforce max users using a simple counter in app config
            connected = current_app.config.setdefault("CONNECTED_USERS", set())
            sid = request.sid
            max_users = int(self.args.max_users) if self.args.max_users else 1
            
            self.logger.info(f"🔌 New connection attempt from {sid}. Current users: {len(connected)}/{max_users}")
            
            if len(connected) >= max_users:
                self.logger.warning(f"🚫 Connection rejected - max users ({max_users}) reached")
                emit("too_many_users", {"message": f"Server is at capacity ({max_users} user limit)"})
                return disconnect()
            
            connected.add(sid)
            self.logger.info(f"✅ Connection accepted for {sid}. Total users: {len(connected)}")

        @self.socketio.on("disconnect")
        def handle_disconnect():
            connected = current_app.config.setdefault("CONNECTED_USERS", set())
            sid = request.sid
            connected.discard(sid)
            
            # Clean up streaming buffers
            self._cleanup_session_buffers(sid)
            
            self.logger.info(f"🔌 User {sid} disconnected. Remaining users: {len(connected)}")

        @self.socketio.on("audio")
        def handle_audio(data: Any):
            try:
                payload = data if isinstance(data, dict) else json.loads(data)
                audio_bytes = bytes(payload["audio"]) if not isinstance(payload["audio"], (bytes, bytearray)) else payload["audio"]
                audio_sample_rate = int(payload.get("audio_sample_rate", 16000))
                processed_data = self._process_audio_input(audio_bytes, audio_sample_rate, request.sid)
                self.model_input_queue.put(processed_data)
                emit("audio_received", {"status": "processing", "session_id": request.sid})
            except Exception as e:
                emit("error", {"message": f"audio processing error: {e}"})


        @self.socketio.on("reset_state")
        def handle_reset_state():
            try:
                reset_data = self._process_reset_request(request.sid)
                self.model_input_queue.put(reset_data)
                emit("state_reset", {"ok": True})
            except Exception as e:
                emit("error", {"message": f"reset error: {e}"})

        @self.socketio.on("text_stream")
        def handle_text_stream(data: Any):
            """Handle streaming text input from client."""
            try:
                session_id = request.sid
                text_chunk = data.get("text", "") if isinstance(data, dict) else str(data)
                
                if text_chunk is not None:
                    self.logger.info(f"📝 Text stream chunk for {session_id}: '{text_chunk[:50]}...'")
                else:
                    self.logger.info(f"📝 Text stream completion signal for {session_id}")
                
                # Initialize text stream buffer if needed
                if session_id not in self.text_streams:
                    self.text_streams[session_id] = ""
                                
                # Accumulate text
                self.text_streams[session_id] += text_chunk
                emit("text_stream_received", {"status": "buffered", "session_id": session_id})

                self.logger.info(f"📝 Text stream complete for {session_id}: '{self.text_streams[session_id]}...'")

                # Collect all available multimodal data for this session
                multimodal_data = self._collect_multimodal_data(session_id, self.text_streams[session_id])
                # Send multimodal request to model
                self.model_input_queue.put(multimodal_data)

                del self.text_streams[session_id]
                
            except Exception as e:
                import traceback
                self.logger.error(f"❌ Text stream error: {e}")
                self.logger.error(f"📋 Text stream traceback: {traceback.format_exc()}")
                emit("error", {"message": f"text stream error: {e}"})

        @self.socketio.on("audio_stream")
        def handle_audio_stream(data: Any):
            """Handle streaming audio input from client with VAD."""
            try:
                session_id = request.sid
                payload = data if isinstance(data, dict) else json.loads(data)
                
                audio_data = payload.get("audio")
                audio_sample_rate = int(payload.get("audio_sample_rate", 16000))

                # Check for completion signal (None)
                if audio_data is None:
                    self.logger.info(f"🎵 Audio stream completion signal for {session_id}")
                    # Just acknowledge, no processing needed
                    emit("audio_stream_received", {"status": "completed", "session_id": session_id})
                    return

                # Convert audio data to bytes
                if isinstance(audio_data, (bytes, bytearray)):
                    audio_bytes = audio_data
                elif isinstance(audio_data, list):
                    # Convert list of floats to int16 PCM bytes
                    import numpy as np
                    audio_array = np.array(audio_data, dtype=np.float32)
                    # Scale float (-1.0 to 1.0) to int16 (-32768 to 32767)
                    audio_int16 = (audio_array * 32767).astype(np.int16)
                    audio_bytes = audio_int16.tobytes()
                else:
                    audio_bytes = bytes(audio_data)
                
                self.logger.info(f"🎵 Audio chunk for {session_id}: {len(audio_bytes)} bytes")
                
                # Thread-safe VAD buffer operations - lock at the top
                with self.vad_buffer_lock:
                    # Log session buffer status
                    if session_id in self.vad_buffers:
                        buffer_size = len(self.vad_buffers[session_id]['audio_data'])
                        duration = self.vad_buffers[session_id]['total_duration']
                        self.logger.debug(f"📊 Buffer status: session={session_id}, size={buffer_size} bytes, duration={duration:.2f}s")
                    # Initialize VAD buffer if needed
                    if session_id not in self.vad_buffers:
                        self.vad_buffers[session_id] = {
                            'audio_data': b'',  # Direct audio bytes instead of chunks
                            'total_duration': 0,
                            'last_speech_end': 0  # Track when speech last ended
                        }
                    # Initialize speech state if needed
                    if session_id not in self._speech_states:
                        self._speech_states[session_id] = {'speech_active': False}
                    
                    # Append audio directly to buffer
                    self.vad_buffers[session_id]['audio_data'] += audio_bytes
                    
                    # Calculate duration (assuming int16 samples)
                    num_samples = len(audio_bytes) // 2  # 2 bytes per int16 sample
                    duration_sec = num_samples / audio_sample_rate
                    self.vad_buffers[session_id]['total_duration'] += duration_sec
                    # Keep only last 10 seconds of audio to prevent memory accumulation
                    max_duration = 10.0  # seconds
                    if self.vad_buffers[session_id]['total_duration'] > max_duration:
                        # Calculate how much audio to remove from the beginning
                        excess_duration = self.vad_buffers[session_id]['total_duration'] - max_duration
                        excess_bytes = int(excess_duration * audio_sample_rate * 2)  # 2 bytes per int16 sample
                        
                        # Remove excess audio from the beginning
                        if excess_bytes > 0:
                            self.vad_buffers[session_id]['audio_data'] = self.vad_buffers[session_id]['audio_data'][excess_bytes:]
                            self.vad_buffers[session_id]['total_duration'] = max_duration
                            self.logger.debug(f"🧹 VAD buffer cleanup for {session_id}: kept last {max_duration}s, removed {excess_bytes} bytes")
                    
                    # Log VAD processing details
                    audio_data = self.vad_buffers[session_id]['audio_data']
                    self.logger.debug(f"🔍 VAD processing: session={session_id}, audio_len={len(audio_data)} bytes, duration={self.vad_buffers[session_id]['total_duration']:.2f}s")
                    
                    # Add memory safety checks before VAD processing
                    if len(audio_data) == 0:
                        self.logger.warning(f"⚠️ Empty audio buffer for {session_id}")
                        speech_timestamps = []
                    else:
                        # Ensure audio buffer is properly aligned
                        if len(audio_data) % 2 != 0:
                            self.vad_buffers[session_id]['audio_data'] = audio_data[:-1]  # Remove odd byte
                            audio_data = self.vad_buffers[session_id]['audio_data']
                            self.logger.debug(f"🔧 Fixed audio alignment for {session_id}")
                        
                        try:
                            speech_timestamps = self.vad.detect_speech(audio_data, audio_sample_rate)
                            self.logger.debug(f"🎤 VAD result: session={session_id}, timestamps_count={len(speech_timestamps)}")
                        except Exception as vad_error:
                            import traceback
                            self.logger.error(f"❌ VAD processing failed: {vad_error}")
                            self.logger.error(f"📋 VAD error traceback: {traceback.format_exc()}")
                            speech_timestamps = []
                    
                    # Process speech if detected
                    if len(speech_timestamps) > 0:
                        # Detect start of a new speech segment (transition to active)
                        if not self._speech_states[session_id]['speech_active']:
                            self._speech_states[session_id]['speech_active'] = True
                            self.logger.info(f"🎙️ New VAD speech detected for {session_id} – clearing current work")
                            # Best-effort: clear all queues globally to cancel prior work
                            self._clear_current_work()
                            emit("audio_stream_received", {"status": "speech_started", "session_id": session_id})
                            # Signal client to clear its audio buffer
                            emit("clear_audio_buffer", {"session_id": session_id})

                        # Get the last speech segment end time
                        last_segment = speech_timestamps[-1]
                        speech_end_time = last_segment['end']
                        
                        # Update last speech end time
                        self.vad_buffers[session_id]['last_speech_end'] = speech_end_time
                        
                        # Check if speech has ended (silence after speech)
                        silence_duration = self.vad_buffers[session_id]['total_duration'] - speech_end_time
                        
                        # If we have > 0.5s of silence after speech
                        if silence_duration > 0.5:
                            self.logger.info(f"🎤 Speech complete in {session_id}: {silence_duration:.2f}s silence detected")
                            
                            # Extract the complete speech (all segments combined)
                            audio_data = self.vad_buffers[session_id]['audio_data']
                            
                            start_sample = int(speech_timestamps[0]['start'] * audio_sample_rate)
                            end_sample = int(last_segment['end'] * audio_sample_rate)
                            start_byte = start_sample * 2
                            end_byte = end_sample * 2
                            
                            # Ensure byte indices are within bounds
                            if start_byte >= len(audio_data) or end_byte > len(audio_data):
                                self.logger.warning(f"⚠️ Speech segment out of bounds for {session_id}: start={start_byte}, end={end_byte}, audio_len={len(audio_data)}")
                                emit("audio_stream_received", {"status": "speech_segment_out_of_bounds", "session_id": session_id})
                                return
                            
                            complete_speech = audio_data[start_byte:end_byte]
                            
                            # Save complete speech to file
                            self._save_vad_speech_to_file(session_id, complete_speech, audio_sample_rate)
                            
                            # Send complete speech to model (ONCE)
                            multimodal_data = self._collect_multimodal_data(session_id, None, complete_speech, audio_sample_rate)
                            self.model_input_queue.put(multimodal_data)
                            
                            # Thread-safe buffer cleanup after processing
                            self.vad_buffers[session_id]['audio_data'] = b''
                            self.vad_buffers[session_id]['total_duration'] = 0
                            self.vad_buffers[session_id]['last_speech_end'] = 0
                            # Mark speech as inactive after processing
                            self._speech_states[session_id]['speech_active'] = False
                            self.logger.debug(f"🧹 VAD buffer reset for {session_id} after speech processing")
                            
                            emit("audio_stream_received", {
                                "status": "speech_complete",
                                "session_id": session_id,
                                "duration": speech_end_time
                            })
                            self.logger.info(f"✅ Complete speech sent to model for {session_id} ({speech_end_time:.2f}s)")
                        else:
                            emit("audio_stream_received", {"status": "speech_ongoing", "session_id": session_id})
                    else:
                        emit("audio_stream_received", {"status": "buffering", "session_id": session_id})
                    
            except Exception as e:
                import traceback
                self.logger.error(f"❌ Audio stream error: {e}")
                self.logger.error(f"📋 Audio stream traceback: {traceback.format_exc()}")
                emit("error", {"message": f"audio stream error: {e}"})

        @self.socketio.on("image_stream")
        def handle_image_stream(data: Any):
            """Handle streaming image input from client."""
            try:
                session_id = request.sid
                payload = data if isinstance(data, dict) else json.loads(data)
                
                image_data = payload.get("image")
                image_format = payload.get("format", "base64")  # base64, url, or binary
                
                # Check if this is a completion signal (image is None)
                if image_data is None:
                    # Process complete image stream
                    images = self.image_streams.get(session_id, [])
                    self.logger.info(f"🖼️ Image stream complete for {session_id}: {len(images)} images")
                    
                    if images:
                        # Convert to list of image paths/URLs for model processing
                        image_list = [img["image"] for img in images]
                        
                        # Collect all available multimodal data for this session (including images)
                        multimodal_data = self._collect_multimodal_data(session_id, None, None, None)
                        multimodal_data["images"] = image_list  # Override with the new images
                        
                        # Send multimodal request to model
                        self.model_input_queue.put(multimodal_data)
                        
                        # Clear buffer
                        del self.image_streams[session_id]
                        
                        # No completion signal sent - client uses timeout to detect completion
                    else:
                        emit("image_stream_received", {"status": "buffered", "session_id": session_id})
                else:
                    self.logger.info(f"🖼️ Image stream chunk for {session_id}: format={image_format}")
                    
                    # Initialize image stream buffer if needed
                    if session_id not in self.image_streams:
                        self.image_streams[session_id] = []
                    
                    # Add image to buffer
                    self.image_streams[session_id].append({
                        "image": image_data,
                        "format": image_format,
                        "timestamp": time.time()
                    })
                    
                    emit("image_stream_received", {"status": "buffered", "session_id": session_id})
                    
            except Exception as e:
                import traceback
                self.logger.error(f"❌ Image stream error: {e}")
                self.logger.error(f"📋 Image stream traceback: {traceback.format_exc()}")
                emit("error", {"message": f"image stream error: {e}"})



def server_process(args, model_input_queue, model_text_output_queue, model_audio_output_queue, model_tool_output_queue, model_tts_text_input_queue, stop_event, host, port, debug, log_dir=None):
    import sys
    import atexit
    import os
    
    # Set up process-level logging
    logger = get_logger('server_process')
    logger.info(f"🚀 VITA Server process started (PID: {os.getpid()})")
    
    # Register cleanup function for unexpected process termination
    def cleanup_on_exit():
        logger.info("🛑 VITA Server process exiting (unexpected termination)")
        logger.info(f"📋 Exit code: {sys.exitcode if hasattr(sys, 'exitcode') else 'unknown'}")
        
        # Log system information
        try:
            import psutil
            process = psutil.Process(os.getpid())
            memory_info = process.memory_info()
            logger.info(f"📊 Final memory usage: RSS={memory_info.rss/1024/1024:.1f}MB, VMS={memory_info.vms/1024/1024:.1f}MB")
        except Exception as e:
            logger.error(f"❌ Error getting memory info: {e}")
    
    atexit.register(cleanup_on_exit)
    
    # Add signal handlers to detect system kills
    import signal
    def signal_handler(signum, frame):
        signal_name = signal.Signals(signum).name
        logger.error(f"🚨 Server process received signal {signal_name} ({signum})")
        logger.error("🛑 This indicates the process is being killed by the system")
        import traceback
        logger.error(f"📋 Signal traceback: {traceback.format_exc()}")
        cleanup_on_exit()
        sys.exit(1)
    
    signal.signal(signal.SIGTERM, signal_handler)  # Termination signal
    signal.signal(signal.SIGQUIT, signal_handler)  # Quit signal
    # Note: SIGKILL cannot be caught or handled
    
    try:
        # Attach external TTS text input queue to server for clearing
        server = VITAServer(args, model_input_queue, model_text_output_queue, model_audio_output_queue, model_tool_output_queue, stop_event, log_dir)
        # Inject a reference so we can clear it on VAD
        server.model_tts_text_input_queue = model_tts_text_input_queue
        server.run(host, port, debug)
    except Exception as e:
        import traceback
        logger.error(f"❌ Fatal error in server process: {e}")
        logger.error(f"📋 Exception type: {type(e).__name__}")
        logger.error(f"📋 Server process traceback: {traceback.format_exc()}")
        raise
    finally:
        logger.info("🏁 VITA Server process ended")

