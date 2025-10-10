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
        self.logger = get_logger('server')
        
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

    def _process_audio_input(self, audio_bytes: bytes, sample_rate: int, session_id: str) -> dict:
        """Process audio input from Flask and prepare for model queue."""
            # self.logger.info(f"🎵 Processing audio input: {len(audio_bytes)} bytes at {sample_rate}Hz for session {session_id}")
        processed_audio = audio_bytes  # Placeholder for actual processing
        return {
            "type": "audio",
            "session_id": session_id,
            "audio_data": processed_audio,
            "sample_rate": sample_rate,
            "timestamp": time.time(),
        }


    def _process_reset_request(self, session_id: str) -> dict:
            # self.logger.info(f"🔄 Processing reset request for session {session_id}")
        return {"type": "reset_state", "session_id": session_id, "timestamp": time.time()}

    def _process_text_responses(self):
        """Process text responses from model manager in a separate thread."""
        while not self.stop_event.is_set():
            try:
                text_response = self.model_text_output_queue.get(timeout=0.1)
                if text_response:
                    session_id = text_response.get("session_id")
                    response_type = text_response.get("type")
                    
                    if response_type == "text" and session_id:
                        text_data = text_response.get("text_data")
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
                pass
            except Exception as e:
                self.logger.error(f"❌ Error processing text response: {e}")
    
    def _process_audio_responses(self):
        """Process audio responses from model manager in a separate thread."""
        while not self.stop_event.is_set():
            try:
                audio_response = self.model_audio_output_queue.get(timeout=0.1)
                if audio_response:
                    session_id = audio_response.get("session_id")
                    response_type = audio_response.get("type")
                    
                    if response_type == "audio" and session_id:
                        audio_data = audio_response.get("audio_data")
                        # Handle streaming audio response (including None for completion)
                        self._handle_streaming_audio_response(session_id, audio_data, False)
                        
            except Empty:
                pass
            except Exception as e:
                self.logger.error(f"❌ Error processing audio response: {e}")

    def run(self, host: str, port: int, debug: bool = False) -> None:
        self.logger.info(f"🌐 Starting server on {host}:{port}")
        import threading
        
        # Start separate threads for text and audio processing
        text_thread = threading.Thread(target=self._process_text_responses, name="TextResponseThread")
        text_thread.daemon = True
        text_thread.start()
        self.logger.info("🔄 Text response processing thread started")
        
        audio_thread = threading.Thread(target=self._process_audio_responses, name="AudioResponseThread")
        audio_thread.daemon = True
        audio_thread.start()
        self.logger.info("🔄 Audio response processing thread started")
        
        self.socketio.run(self.app, host=host, port=port, debug=debug, allow_unsafe_werkzeug=True)
    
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
            filename = f"{timestamp}_audio_{session_id}.wav"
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

    def _collect_multimodal_data(self, session_id: str, text: str = None, audio: bytes = None, sample_rate: int = None):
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
                    sample_rate = audio_chunks[0]["sample_rate"]
            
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
                "sample_rate": sample_rate,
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
                "sample_rate": sample_rate,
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
            
            if text_chunk is None:
                # Completion signal - send None and cleanup
                complete_text = self.response_text_streams[session_id]
                self.logger.info(f"📝 Text response stream complete for {session_id}: '{complete_text[:100]}...'")
                
                # Save complete text to file
                self._save_text_to_file(session_id, complete_text)
                
                self.socketio.emit("text_response_stream", {
                    "text": None,
                    "session_id": session_id
                }, to=session_id)
                
                # Clear buffer
                del self.response_text_streams[session_id]
            else:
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
            # Check for completion signal (audio_data is None)
            if audio_data is None:
                # Completion signal - send None and cleanup
                audio_chunks = self.response_audio_streams.get(session_id, [])
                self.logger.info(f"🎵 Audio response stream complete for {session_id}: {len(audio_chunks)} chunks")
                
                # Save complete audio to file
                if audio_chunks:
                    self._save_audio_to_file(session_id, audio_chunks)
                
                self.socketio.emit("audio_response_stream", {
                    "audio": None,
                    "session_id": session_id,
                    "sample_rate": 24000
                }, to=session_id)
                
                # Clear buffer
                if session_id in self.response_audio_streams:
                    del self.response_audio_streams[session_id]
            else:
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
                    "sample_rate": audio_data.get("sample_rate", 24000)
                }, to=session_id)
                
        except Exception as e:
            self.logger.error(f"❌ Error handling streaming audio response: {e}")

    def _handle_streaming_image_response(self, session_id: str, image_data: str, is_complete: bool):
        """Handle streaming image response from model."""
        try:
            # Check for completion signal (image_data is None)
            if image_data is None:
                # Completion signal - send None and cleanup
                images = self.response_image_streams.get(session_id, [])
                self.logger.info(f"🖼️ Image response stream complete for {session_id}: {len(images)} images")
                
                # Save complete images to file
                if images:
                    self._save_images_to_file(session_id, images)
                
                self.socketio.emit("image_response_stream", {
                    "image": None,
                    "session_id": session_id
                }, to=session_id)
                
                # Clear buffer
                if session_id in self.response_image_streams:
                    del self.response_image_streams[session_id]
            else:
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
                sample_rate = int(payload.get("sample_rate", 16000))
                processed_data = self._process_audio_input(audio_bytes, sample_rate, request.sid)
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
                
                # Check if this is a completion signal (text is None)
                if text_chunk is None:
                    # Process complete text stream
                    complete_text = self.text_streams[session_id]
                    self.logger.info(f"📝 Text stream complete for {session_id}: '{complete_text[:100]}...'")
                    
                    # Collect all available multimodal data for this session
                    multimodal_data = self._collect_multimodal_data(session_id, complete_text)
                    
                    # Send multimodal request to model
                    self.model_input_queue.put(multimodal_data)
                    
                    # Clear text buffer
                    del self.text_streams[session_id]
                    
                    # Send completion signal back to client
                    emit("text_stream", {"text": None, "session_id": session_id})
                else:
                    # Accumulate text
                    self.text_streams[session_id] += text_chunk
                    emit("text_stream_received", {"status": "buffered", "session_id": session_id})
                    
            except Exception as e:
                self.logger.error(f"❌ Text stream error: {e}")
                emit("error", {"message": f"text stream error: {e}"})

        @self.socketio.on("audio_stream")
        def handle_audio_stream(data: Any):
            """Handle streaming audio input from client."""
            try:
                session_id = request.sid
                payload = data if isinstance(data, dict) else json.loads(data)
                
                audio_data = payload.get("audio")
                sample_rate = int(payload.get("sample_rate", 16000))
                
                # Check if this is a completion signal (audio is None)
                if audio_data is None:
                    # Process complete audio stream
                    audio_chunks = self.audio_streams.get(session_id, [])
                    self.logger.info(f"🎵 Audio stream complete for {session_id}: {len(audio_chunks)} chunks")
                    
                    if audio_chunks:
                        # Combine all audio chunks
                        combined_audio = b''.join([chunk["audio"] for chunk in audio_chunks])
                        
                        # Collect all available multimodal data for this session (including audio)
                        multimodal_data = self._collect_multimodal_data(session_id, None, combined_audio, sample_rate)
                        
                        # Send multimodal request to model
                        self.model_input_queue.put(multimodal_data)
                        
                        # Clear buffer
                        del self.audio_streams[session_id]
                        
                        # Send None message to signal completion
                        emit("audio_stream", {"audio": None, "session_id": session_id, "sample_rate": sample_rate})
                    else:
                        emit("audio_stream_received", {"status": "buffered", "session_id": session_id})
                else:
                    # Convert audio data to bytes
                    audio_bytes = bytes(audio_data) if not isinstance(audio_data, (bytes, bytearray)) else audio_data
                    
                    self.logger.info(f"🎵 Audio stream chunk for {session_id}: {len(audio_bytes)} bytes")
                    
                    # Initialize audio stream buffer if needed
                    if session_id not in self.audio_streams:
                        self.audio_streams[session_id] = []
                    
                    # Add audio chunk to buffer
                    self.audio_streams[session_id].append({
                        "audio": audio_bytes,
                        "sample_rate": sample_rate,
                        "timestamp": time.time()
                    })
                    
                    emit("audio_stream_received", {"status": "buffered", "session_id": session_id})
                    
            except Exception as e:
                self.logger.error(f"❌ Audio stream error: {e}")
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
                        
                        # Send None message to signal completion
                        emit("image_stream", {"image": None, "session_id": session_id})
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
                self.logger.error(f"❌ Image stream error: {e}")
                emit("error", {"message": f"image stream error: {e}"})



def server_process(args, model_input_queue, model_text_output_queue, model_audio_output_queue, stop_event, host, port, debug, log_dir=None):
    server = VITAServer(args, model_input_queue, model_text_output_queue, model_audio_output_queue, stop_event, log_dir)
    server.run(host, port, debug)


