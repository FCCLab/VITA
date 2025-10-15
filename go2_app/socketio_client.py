#!/usr/bin/env python3
"""
SocketIO client for VITA server communication.

This module contains the VITASocketIOClient class for handling
communication with the VITA server.
"""

import socketio
import time
from go2_app.logging import get_class_logger


class VITASocketIOClient:
    """SocketIO client for VITA server communication."""
    
    def __init__(self):
        self.sio = socketio.Client()
        self.connection_lost = False
        self.received_data = {
            'text_chunks': [],
            'complete_text': '',
            'audio_chunks': [],
            'complete_audio': [],
            'tool_results': []
        }
        self.last_data_time = {'timestamp': time.time()}
        self.audio_stream_count = 0
        self.audio_player = None  # Will be set by the application
        self.audio_recorder = None  # Will be set by the application
        self.go2_ros = None  # Will be set by the application for robot control
        self.logger = get_class_logger('VITASocketIOClient')
        
        # Statistics tracking
        self.stats = {
            'audio_dl': 0,  # audio download (received)
            'audio_ul': 0,  # audio upload (sent)
            'text_dl': 0,   # text download (received)
            'text_ul': 0,   # text upload (sent)
            'robot_commands_received': 0,
            'tool_results_received': 0,
            'last_stats_time': time.time()
        }
        
        self._setup_event_handlers()
    
    def cleanup(self):
        """Cleanly shutdown client and associated resources."""
        try:
            # Disconnect socket
            self.disconnect()
        except Exception as e:
            self.logger.error(f"❌ Error during disconnect: {e}")
        
        # Best-effort cleanup of attached audio components
        try:
            if self.audio_player and hasattr(self.audio_player, 'close'):
                self.audio_player.close()
        except Exception as e:
            self.logger.error(f"❌ Error closing audio player: {e}")
        
        try:
            if self.audio_recorder:
                # Prefer stop_recording() then cleanup() if available
                if hasattr(self.audio_recorder, 'stop_recording'):
                    self.audio_recorder.stop_recording()
                if hasattr(self.audio_recorder, 'cleanup'):
                    self.audio_recorder.cleanup()
        except Exception as e:
            self.logger.error(f"❌ Error cleaning up audio recorder: {e}")
        
        self.logger.info("🧹 VITASocketIOClient cleanup complete")
    
    def set_audio_player(self, audio_player):
        """Set the audio player for playing received audio responses."""
        self.audio_player = audio_player
        self.logger.info("🔊 Audio player connected to SocketIO client")
    
    def set_audio_recorder(self, audio_recorder):
        """Set the audio recorder for recording audio input."""
        self.audio_recorder = audio_recorder
        self.logger.info("🎤 Audio recorder connected to SocketIO client")
    
    def set_go2_ros(self, go2_ros):
        """Attach Go2ROS controller for executing robot commands."""
        self.go2_ros = go2_ros
        self.logger.info("🤖 Go2ROS controller connected to SocketIO client")
    
    def connect(self, server_url='http://127.0.0.1:8081'):
        """Connect to the VITA server."""
        try:
            self.logger.info(f"🔌 Connecting to VITA server at {server_url}")
            self.sio.connect(server_url)
            self.logger.info("✅ Connected to VITA server")
            self._setup_event_handlers()
            return True
        except Exception as e:
            self.logger.error(f"❌ Failed to connect to VITA server: {e}")
            return False
    
    def disconnect(self):
        """Disconnect from the VITA server."""
        try:
            self.sio.disconnect()
            self.logger.info("🔌 Disconnected from VITA server")
        except Exception as e:
            self.logger.error(f"❌ Error disconnecting from VITA server: {e}")
    
    def _setup_event_handlers(self):
        """Setup SocketIO event handlers."""
        
        @self.sio.event
        def connect():
            self.logger.info("🔌 SocketIO connected")
            self.connection_lost = False
        
        @self.sio.event
        def disconnect():
            self.logger.info("🔌 SocketIO disconnected")
            self.connection_lost = True
        
        @self.sio.event
        def connect_error(data):
            self.logger.error(f"❌ SocketIO connection error: {data}")
            self.connection_lost = True
        
        @self.sio.event
        def clear_audio_buffer(data):
            self.logger.info(f"🧹 Clear audio buffer: {data}")
            if self.audio_player:
                self.audio_player.clear_buffer()
        
        @self.sio.event
        def text_response_stream(data):
            self.last_data_time['timestamp'] = time.time()
            text_data = data.get('text')
            if text_data is None:
                self.logger.info(f"📥 Text response stream complete: {data}")
                # Write complete text response to file
                if self.received_data['complete_text']:
                    try:
                        with open('logs/received_text.txt', 'a', encoding='utf-8') as f:
                            f.write(f"\nComplete text response:\n")
                            f.write(f"{self.received_data['complete_text']}\n")
                            f.write("="*80 + "\n")
                        self.logger.info(f"📝 Saved complete text response to file ({len(self.received_data['complete_text'])} chars)")
                    except Exception as e:
                        self.logger.error(f"❌ Error writing text to file: {e}")
            else:
                # Update statistics instead of logging every message
                self.stats['text_dl'] += 1
                self.received_data['text_chunks'].append(text_data)
                self.received_data['complete_text'] += text_data
                
                # Write individual text chunk to file
                try:
                    with open('logs/received_text.txt', 'a', encoding='utf-8') as f:
                        f.write(text_data)
                except Exception as e:
                    self.logger.error(f"❌ Error writing text chunk to file: {e}")
        
        @self.sio.event
        def audio_stream_complete(data):
            self.logger.info(f"📥 Audio stream complete: {data}")
            # Write complete audio response to file
            if self.received_data['complete_audio']:
                try:
                    with open('logs/received_audio.txt', 'a', encoding='utf-8') as f:
                        f.write(f"\nComplete audio response:\n")
                        f.write(f"Audio chunks: {len(self.received_data['complete_audio'])}\n")
                        f.write("="*80 + "\n")
                    self.logger.info(f"📝 Saved complete audio response to file ({len(self.received_data['complete_audio'])} chunks)")
                except Exception as e:
                    self.logger.error(f"❌ Error writing audio to file: {e}")
        
        @self.sio.event
        def audio_response_stream(data):
            self.last_data_time['timestamp'] = time.time()
            audio_data = data.get('audio')
            if audio_data is None:
                self.logger.info(f"📥 Audio response stream complete: {data}")
                # Write complete audio response to file
                if self.received_data['complete_audio']:
                    try:
                        with open('logs/received_audio.txt', 'a', encoding='utf-8') as f:
                            f.write(f"\nComplete audio response:\n")
                            f.write(f"Audio chunks: {len(self.received_data['complete_audio'])}\n")
                            f.write("="*80 + "\n")
                        self.logger.info(f"📝 Saved complete audio response to file ({len(self.received_data['complete_audio'])} chunks)")
                    except Exception as e:
                        self.logger.error(f"❌ Error writing audio to file: {e}")
            else:
                # Update statistics instead of logging every message
                self.stats['audio_dl'] += 1
                self.received_data['audio_chunks'].append(audio_data)
                self.received_data['complete_audio'].extend(audio_data)
                
                # Play audio if audio player is available
                if self.audio_player:
                    try:
                        self.audio_player.write_audio(audio_data)
                    except Exception as e:
                        self.logger.error(f"❌ Error playing audio: {e}")
                
                # Write individual audio chunk to file
                try:
                    with open('logs/received_audio.txt', 'a', encoding='utf-8') as f:
                        f.write(f"Audio chunk {self.stats['audio_dl']}: {len(audio_data)} samples\n")
                except Exception as e:
                    self.logger.error(f"❌ Error writing audio chunk to file: {e}")
        
        @self.sio.event
        def tool_result(data):
            self.last_data_time['timestamp'] = time.time()
            self.stats['tool_results_received'] += 1
            self.received_data['tool_results'].append(data)
            self.logger.info(f"🔧 Tool result received: {data}")

        @self.sio.event
        def robot_command(data):
            """Handle robot command messages from server."""
            self.last_data_time['timestamp'] = time.time()
            self.stats['robot_commands_received'] += 1
            self.logger.info(f"🤖 Robot command received:\n---\n{data}\n---")

            command = data.get('command', {})
            try:
                ok = self.go2_ros.send_robot_command(command)
                if not ok:
                    self.logger.error(f"❌ Failed to execute robot command: {command}")
            except Exception as e:
                self.logger.error(f"❌ Exception executing robot command '{command}': {e}")
    
    def emit_audio_stream(self, audio_data, sample_rate):
        """Emit audio data to the server."""
        # Check if we're connected before attempting to emit
        if not self.sio.connected:
            self.logger.debug(f"🔌 Not connected to server, skipping audio stream emission")
            return False
        
        try:
            self.sio.emit('audio_stream', {
                'audio': audio_data,
                'sample_rate': sample_rate
            })
            self.audio_stream_count += 1
            self.stats['audio_ul'] += 1
            self.logger.info(f"📤 Emitted audio stream: {len(audio_data)} samples at {sample_rate}Hz")
            return True
        except Exception as e:
            self.logger.error(f"❌ Error emitting audio stream: {e}")
            return False
    
    def emit_text(self, text):
        """Emit text data to the server."""
        # Check if we're connected before attempting to emit
        if not self.sio.connected:
            self.logger.debug(f"🔌 Not connected to server, skipping text emission")
            return False
        
        try:
            self.sio.emit('text', {'text': text})
            self.stats['text_ul'] += 1
            self.logger.info(f"📤 Emitted text: {text}")
            return True
        except Exception as e:
            self.logger.error(f"❌ Error emitting text: {e}")
            return False
    
    def get_stats(self):
        """Get connection statistics."""
        return {
            'connection_lost': self.connection_lost,
            'last_data_time': self.last_data_time,
            'stats': self.stats,
            'received_data_counts': {
                'text_chunks': len(self.received_data['text_chunks']),
                'audio_chunks': len(self.received_data['audio_chunks']),
                'tool_results': len(self.received_data['tool_results'])
            }
        }
    
    def clear_received_data(self):
        """Clear all received data."""
        self.received_data = {
            'text_chunks': [],
            'complete_text': '',
            'audio_chunks': [],
            'complete_audio': [],
            'tool_results': []
        }
        self.stats = {
            'audio_dl': 0,
            'audio_ul': 0,
            'text_dl': 0,
            'text_ul': 0,
            'robot_commands_received': 0,
            'tool_results_received': 0,
            'last_stats_time': time.time()
        }
        self.audio_stream_count = 0
        self.logger.info("🧹 Cleared all received data")
