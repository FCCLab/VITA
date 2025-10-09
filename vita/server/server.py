"""
Web server for VITA.
Runs as a separate process and communicates with model manager via queues.
"""

from __future__ import annotations

import json
import time
import logging
import os
from typing import Any
from queue import Empty
from datetime import datetime

from flask import Flask, current_app, request
from flask_socketio import SocketIO, emit, disconnect


class VITAServer:
    """Main server class that runs as a separate process."""

    def __init__(self, args, model_input_queue, model_text_output_queue, model_audio_output_queue, stop_event, log_dir=None):
        self.args = args
        self.model_input_queue = model_input_queue  # Queue to send processed data to model
        self.model_text_output_queue = model_text_output_queue  # Queue to receive text responses from model
        self.model_audio_output_queue = model_audio_output_queue  # Queue to receive audio chunks from model
        self.stop_event = stop_event
        self.app = None
        self.socketio = None
        self.logger = self._setup_logging(log_dir or './logs', getattr(args, 'debug', False))
        
        # Audio collection for saving to files
        self.audio_sessions = {}  # session_id -> list of audio chunks
        
        self.logger.info("-" * 20)
        self.logger.info("🚀 VITAServer process starting...")
        self._setup_server()

    def _setup_logging(self, log_dir: str, debug: bool = False) -> logging.Logger:
        """Set up logging for server process."""
        os.makedirs(log_dir, exist_ok=True)
        
        logger = logging.getLogger('vita_server')
        logger.setLevel(logging.DEBUG if debug else logging.INFO)
        
        # Remove existing handlers
        for handler in logger.handlers[:]:
            logger.removeHandler(handler)
        
        # File handler
        log_file = os.path.join(log_dir, 'vita_server.log')
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(logging.DEBUG if debug else logging.INFO)
        
        # Formatter
        formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        file_handler.setFormatter(formatter)
        
        logger.addHandler(file_handler)
        
        return logger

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

    def _process_audio_input(self, audio_bytes: bytes, sample_rate: int, session_id: str) -> dict:
        """Process audio input from Flask and prepare for model queue."""
        self.logger.info(f"🎵 Processing audio input: {len(audio_bytes)} bytes at {sample_rate}Hz for session {session_id}")
        processed_audio = audio_bytes  # Placeholder for actual processing
        return {
            "type": "audio",
            "session_id": session_id,
            "audio_data": processed_audio,
            "sample_rate": sample_rate,
            "timestamp": time.time(),
        }

    def _process_multimodal_input(self, text: str, images: list, audio: str, session_id: str) -> dict:
        """Process multimodal input from Flask and prepare for model queue."""
        self.logger.info(f"📝 Processing multimodal input for session {session_id}:")
        self.logger.info(f"   Text: {text[:100]}...")
        self.logger.info(f"   Images: {len(images) if images else 0}")
        self.logger.info(f"   Audio: {audio if audio else 'None'}")
        
        multimodal_data = {
            "type": "multimodal",
            "session_id": session_id,
            "text": text,
            "images": images,
            "audio": audio,
            "timestamp": time.time(),
        }
        
        return multimodal_data

    def _process_reset_request(self, session_id: str) -> dict:
        self.logger.info(f"🔄 Processing reset request for session {session_id}")
        return {"type": "reset_state", "session_id": session_id, "timestamp": time.time()}

    def _process_model_responses(self):
        """Process responses from model manager in a separate thread."""
        while not self.stop_event.is_set():
            try:
                # Process text responses
                try:
                    text_response = self.model_text_output_queue.get(timeout=0.1)
                    if text_response:
                        session_id = text_response.get("session_id")
                        response_type = text_response.get("type")
                        self.logger.info(f"📨 Received text response: {response_type} for session {session_id}")
                        
                        if response_type == "text" and session_id:
                            text_data = text_response.get("text_data")
                            if text_data:
                                self.socketio.emit("text_response", {"text": text_data}, to=session_id)
                        
                        elif response_type == "tool_result" and session_id:
                            tool_name = text_response.get("tool_name")
                            result = text_response.get("result")
                            self.logger.info(f"🔧 Tool result: {tool_name} -> {result}")
                            self.socketio.emit("tool_result", {
                                "tool_name": tool_name,
                                "result": result
                            }, to=session_id)

                        elif response_type == "tool_error" and session_id:
                            error = text_response.get("error")
                            self.logger.error(f"🔧 Tool error: {error}")
                            self.socketio.emit("tool_error", {"error": error}, to=session_id)
                except Empty:
                    pass
                
                # Process audio responses
                try:
                    audio_response = self.model_audio_output_queue.get(timeout=0.1)
                    if audio_response:
                        session_id = audio_response.get("session_id")
                        response_type = audio_response.get("type")
                        self.logger.info(f"🔊 Received audio response: {response_type} for session {session_id}")
                        
                        if response_type == "audio" and session_id:
                            audio_data = audio_response.get("audio_data")
                            if audio_data:
                                audio_chunk = audio_data.get("audio_chunk")
                                
                                if audio_chunk is None:
                                    # Completion signal - save and cleanup
                                    if session_id in self.audio_sessions:
                                        self._save_audio_to_file(session_id, self.audio_sessions[session_id])
                                        # Clean up session data
                                        del self.audio_sessions[session_id]
                                        self.logger.info(f"✅ Audio session {session_id} completed and saved")
                                else:
                                    # Regular audio chunk - collect
                                    if session_id not in self.audio_sessions:
                                        self.audio_sessions[session_id] = []
                                    self.audio_sessions[session_id].append(audio_chunk)
                                
                                # Emit to client
                                # Convert numpy array to list for JSON serialization
                                audio_chunk_serializable = audio_chunk.tolist() if hasattr(audio_chunk, 'tolist') else audio_chunk

                                self.socketio.emit("audio_response", {
                                    "audio_chunk": audio_chunk_serializable,
                                    "session_id": audio_data.get("session_id"),
                                    "sample_rate": audio_data.get("sample_rate", 24000),
                                    "timestamp": audio_data.get("timestamp")
                                }, to=session_id)
                except Empty:
                    pass
                    
            except Exception as e:
                self.logger.error(f"❌ Error processing model response: {e}")

    def run(self, host: str, port: int, debug: bool = False) -> None:
        self.logger.info(f"🌐 Starting server on {host}:{port}")
        import threading
        response_thread = threading.Thread(target=self._process_model_responses)
        response_thread.daemon = True
        response_thread.start()
        self.logger.info("🔄 Response processing thread started")
        self.socketio.run(self.app, host=host, port=port, debug=debug, allow_unsafe_werkzeug=True)
    
    def _save_audio_to_file(self, session_id: str, audio_chunks: list):
        """Save collected audio chunks to a file in the waves directory."""
        try:
            import numpy as np
            import soundfile as sf
            from datetime import datetime
            
            if not audio_chunks:
                self.logger.warning(f"⚠️ No audio chunks to save for session {session_id}")
                return
            
            # Combine all audio chunks
            combined_audio = np.concatenate(audio_chunks)
            
            # Create waves directory if it doesn't exist
            waves_dir = "waves"
            os.makedirs(waves_dir, exist_ok=True)
            
            # Generate filename with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"session_{session_id}_{timestamp}.wav"
            filepath = os.path.join(waves_dir, filename)
            
            # Save audio file
            sf.write(filepath, combined_audio, 24000, format="WAV", subtype="FLOAT")
            self.logger.info(f"💾 Audio saved to {filepath} ({len(combined_audio)} samples)")
            
        except Exception as e:
            self.logger.error(f"❌ Error saving audio for session {session_id}: {e}")

    def _register_routes(self):
        @self.app.route("/")
        def index():
            return "VITA Server is running"

        @self.app.route("/health")
        def health():
            return {"status": "healthy", "model_loaded": True}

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
            self.logger.info(f"🔌 User {sid} disconnected. Remaining users: {len(connected)}")

        @self.socketio.on("audio")
        def handle_audio(data: Any):
            try:
                payload = data if isinstance(data, dict) else json.loads(data)
                audio_bytes = bytes(payload["audio"]) if not isinstance(payload["audio"], (bytes, bytearray)) else payload["audio"]
                sample_rate = int(payload.get("sample_rate", 16000))
                processed_data = self._process_audio_input(audio_bytes, sample_rate, request.sid)
                self.model_input_queue.put(processed_data)
                emit("audio_received", {"status": "processing", "session_id": request.sid})
            except Exception as e:
                emit("error", {"message": f"audio processing error: {e}"})

        @self.socketio.on("multimodal")
        def handle_multimodal(data: Any):
            try:
                # Parse multimodal input
                if isinstance(data, str):
                    # Simple text input
                    text_input = data
                    images = []
                    audio = None
                else:
                    # Structured input
                    text_input = data.get("text", "")
                    images = data.get("images", [])
                    audio = data.get("audio")
                
                # Process the multimodal input
                processed_data = self._process_multimodal_input(text_input, images, audio, request.sid)
                
                # Send processed data to model via queue
                self.logger.info(f"📤 Sending request to model queue: {processed_data['type']} for session {processed_data['session_id']}")
                self.model_input_queue.put(processed_data)
                self.logger.info(f"✅ Request queued successfully")
                
                # Send acknowledgment to client
                emit("multimodal_received", {"status": "processing", "session_id": request.sid})
                
            except Exception as e:
                emit("error", {"message": f"multimodal processing error: {e}"})

        @self.socketio.on("reset_state")
        def handle_reset_state():
            try:
                reset_data = self._process_reset_request(request.sid)
                self.model_input_queue.put(reset_data)
                emit("state_reset", {"ok": True})
            except Exception as e:
                emit("error", {"message": f"reset error: {e}"})


def server_process(args, model_input_queue, model_text_output_queue, model_audio_output_queue, stop_event, host, port, debug, log_dir=None):
    server = VITAServer(args, model_input_queue, model_text_output_queue, model_audio_output_queue, stop_event, log_dir)
    server.run(host, port, debug)


