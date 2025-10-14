#!/usr/bin/env python3
import os
import sys
import time
import threading
import signal
import atexit
from typing import List, Optional
import rclpy
from rclpy.node import Node
from std_msgs.msg import String

# Ensure we can import shared Go2 app modules and set ROS env first
GO2_APP_DIR = '/home/unitree/vlaa/vita/go2'
if GO2_APP_DIR not in sys.path:
    sys.path.insert(0, GO2_APP_DIR)

# Source ROS overlay and set LD_LIBRARY_PATH before importing go2_common/go2_ros_simple
try:
    from setup_ros_env import setup_ros_environment  # type: ignore
    setup_ros_environment()
except Exception:
    pass

from go2_common import (  # noqa: E402
    VITASocketIOClient,
    AudioRecorder,
    RingBufferAudioPlayer,
    Go2ROS,
    SAMPLE_RATE,
    INPUT_GAIN,
    INPUT_DEVICE_INDEX,
    RECORDING_SAVE_ENABLED,
    RECORDING_SAVE_INTERVAL,
    AUDIO_PLAYBACK_AVAILABLE,
    AUDIO_RECORDING_AVAILABLE,
    list_available_devices,
    list_available_speakers,
    get_class_logger,
)


class ThreadManager:
    """Manages all threads in the application with proper shutdown handling."""
    
    def __init__(self):
        self.threads: List[threading.Thread] = []
        self.stop_events: List[threading.Event] = []
        self.shutdown_lock = threading.Lock()
        self.shutdown_initiated = False
        
        # Register cleanup handlers
        atexit.register(self.cleanup_all)
        signal.signal(signal.SIGTERM, self._signal_handler)
        signal.signal(signal.SIGINT, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals."""
        signal_name = signal.Signals(signum).name
        print(f"⚠️ Received signal {signal_name} ({signum}), initiating graceful shutdown...")
        self.cleanup_all()
        sys.exit(0)
    
    def add_thread(self, thread: threading.Thread, stop_event: Optional[threading.Event] = None) -> threading.Event:
        """Add a thread to be managed."""
        with self.shutdown_lock:
            if self.shutdown_initiated:
                raise RuntimeError("Cannot add threads after shutdown initiated")
            
            self.threads.append(thread)
            if stop_event is None:
                stop_event = threading.Event()
            self.stop_events.append(stop_event)
            return stop_event
    
    def stop_all_threads(self, timeout: float = 5.0):
        """Stop all managed threads gracefully."""
        with self.shutdown_lock:
            if self.shutdown_initiated:
                return
            self.shutdown_initiated = True
        
        print("🛑 Stopping all threads...")
        
        # Signal all threads to stop
        for stop_event in self.stop_events:
            stop_event.set()
        
        # Wait for threads to finish
        for i, thread in enumerate(self.threads):
            if thread.is_alive():
                print(f"⏳ Waiting for thread {thread.name} to finish...")
                thread.join(timeout=timeout)
                if thread.is_alive():
                    print(f"⚠️ Thread {thread.name} did not stop within {timeout}s")
                else:
                    print(f"✅ Thread {thread.name} stopped")
        
        print("✅ All threads stopped")
    
    def cleanup_all(self):
        """Cleanup all resources."""
        self.stop_all_threads()


class ControlNode(Node):
    def __init__(self):
        super().__init__('vita_go2_control_node')
        
        # Initialize thread manager
        self.thread_manager = ThreadManager()
        
        # Parameters
        self.declare_parameter('server', '127.0.0.1')
        self.declare_parameter('port', 8081)
        self.declare_parameter('input_gain', INPUT_GAIN)
        self.declare_parameter('device', 'blink500b2')  # 'default' or 'blink500b2'
        self.declare_parameter('save_recordings', RECORDING_SAVE_ENABLED)
        self.declare_parameter('save_interval', RECORDING_SAVE_INTERVAL)

        self.server = self.get_parameter('server').get_parameter_value().string_value
        self.port = self.get_parameter('port').get_parameter_value().integer_value
        self.input_gain = float(self.get_parameter('input_gain').get_parameter_value().double_value)
        self.device_pref = self.get_parameter('device').get_parameter_value().string_value
        self.save_recordings = bool(self.get_parameter('save_recordings').get_parameter_value().bool_value)
        self.save_interval = int(self.get_parameter('save_interval').get_parameter_value().integer_value)

        # Status publisher
        self.status_pub = self.create_publisher(String, 'vita_go2/status', 10)
        self.status_timer = self.create_timer(1.0, self._publish_status)

        # Logger bridging
        self.logger = get_class_logger('Go2MainROS')
        self.get_logger().info('Starting vita_go2_control node')

        # App components
        self.client = VITASocketIOClient()
        self.recorder = AudioRecorder(input_gain=self.input_gain, save_enabled=self.save_recordings, save_interval=self.save_interval)
        self.audio_player = RingBufferAudioPlayer(buffer_size_seconds=50)
        self.go2_ros = Go2ROS()
        
        # Connect recorder to client (audio player will be connected after it's started)
        self.client.set_audio_recorder(self.recorder)

        # Threads and control flags
        self._threads_started = False
        self._stop_event = self.thread_manager.add_thread(
            threading.Thread(target=self._run_loop, name="MainWorkerThread", daemon=True)
        )
        
        # Start the main worker thread
        worker_thread = threading.Thread(target=self._run_loop, name="MainWorkerThread", daemon=True)
        self.thread_manager.add_thread(worker_thread, self._stop_event)
        worker_thread.start()

    def _publish_status(self):
        msg = String()
        msg.data = f"server={self.server}:{self.port} connected={not self.client.connection_lost} chunks={self.client.audio_stream_count}"
        self.status_pub.publish(msg)

    def _connect(self):
        # Check if already connected
        if self.client.sio.connected:
            self.get_logger().warn('Already connected to VITA server')
            return
        
        server_url = f'http://{self.server}:{self.port}'
        self.get_logger().info(f'Connecting to VITA server at {server_url}...')
        self.client.connect(server_url)
        self.get_logger().info('Connected to VITA server')

    def _start_audio_components(self):
        # List audio devices once
        list_available_devices()
        list_available_speakers()

        # Setup recorder device
        device_preference = 'blink500b2' if self.device_pref == 'blink500b2' else 'default'
        if not self.recorder.find_and_setup_device(device_preference):
            self.get_logger().error('Cannot setup audio input device. Node will continue without recording.')
        else:
            self.get_logger().info('Audio input device configured')

        # Start audio player with thread management
        if AUDIO_PLAYBACK_AVAILABLE:
            self.audio_player.start()
            # Add audio player thread to manager
            if hasattr(self.audio_player, 'thread') and self.audio_player.thread:
                self.thread_manager.add_thread(
                    self.audio_player.thread, 
                    self.audio_player.thread_stop
                )
            # Wait a moment for the audio player to fully start
            time.sleep(0.5)
            # Connect audio player to client after it's started and running
            if self.audio_player.is_running():
                self.client.set_audio_player(self.audio_player)
                self.get_logger().info('Audio player thread started, managed, and connected to client')
            else:
                self.get_logger().error('Audio player failed to start properly')

        # Start recorder
        if AUDIO_RECORDING_AVAILABLE:
            if self.recorder.start_recording():
                self.get_logger().info('Recording started successfully')
            else:
                self.get_logger().error('Failed to start recording')

    def _process_tool_commands(self):
        if hasattr(self.client, 'received_data') and self.client.received_data.get('tool_results'):
            tool_results = self.client.received_data['tool_results']
            if tool_results:
                self.get_logger().info(f'Processing {len(tool_results)} tool command(s)...')
                for tool_result in tool_results:
                    tool_name = tool_result.get('tool_name', tool_result.get('name', 'unknown'))
                    self.get_logger().info(f'Executing tool: {tool_name}')
                    success, message = self.go2_ros.execute_tool_command(tool_result)
                    if success:
                        self.get_logger().info(f"Tool '{tool_name}' executed successfully: {message}")
                    else:
                        self.get_logger().error(f"Tool '{tool_name}' failed: {message}")
                # Clear processed commands
                self.client.received_data['tool_results'] = []

    def _run_loop(self):
        first_connection = True
        try:
            while not self._stop_event.is_set():
                try:
                    if not first_connection:
                        self.get_logger().info('Attempting to reconnect...')
                    self._connect()
                    if not self._threads_started:
                        self._start_audio_components()
                        self._threads_started = True
                    first_connection = False

                    # Inner loop while connected
                    while not self._stop_event.is_set():
                        if self.client.connection_lost:
                            self.get_logger().warn('Connection lost, attempting to reconnect...')
                            break
                        # Read and send audio
                        audio_data = self.recorder.read_audio_chunk()
                        if audio_data and self.client.sio.connected:
                            self.client.emit_audio_stream(audio_data, self.recorder.server_sample_rate)
                        # Process tool commands
                        self._process_tool_commands()
                        time.sleep(0.1)
                except Exception as e:
                    self.get_logger().error(f'Connection failed: {e}')
                    time.sleep(1.0)
                    continue
        finally:
            # Cleanup will be handled by destroy_node
            self.get_logger().info('Main worker loop stopped')

    def _cleanup_components(self):
        """Clean up all components in proper order."""
        self.get_logger().info('Starting component cleanup...')
        
        # Stop audio player
        try:
            if hasattr(self, 'audio_player') and self.audio_player:
                self.audio_player.stop()
                self.get_logger().info('Audio player stopped')
        except Exception as e:
            self.get_logger().error(f'Error stopping audio player: {e}')
        
        # Stop recorder
        try:
            if hasattr(self, 'recorder') and self.recorder:
                self.recorder.stop_recording()
                self.get_logger().info('Audio recorder stopped')
        except Exception as e:
            self.get_logger().error(f'Error stopping recorder: {e}')
        
        # Cleanup client
        try:
            if hasattr(self, 'client') and self.client:
                self.client.cleanup()
                self.get_logger().info('VITA client cleaned up')
        except Exception as e:
            self.get_logger().error(f'Error cleaning up client: {e}')
        
        # Cleanup Go2ROS
        try:
            if hasattr(self, 'go2_ros') and self.go2_ros:
                if hasattr(self.go2_ros, 'cleanup'):
                    self.go2_ros.cleanup()
                self.get_logger().info('Go2ROS cleaned up')
        except Exception as e:
            self.get_logger().error(f'Error cleaning up Go2ROS: {e}')
        
        self.get_logger().info('Component cleanup completed')

    def destroy_node(self):
        """Destroy the node with proper cleanup."""
        self.get_logger().info('Destroying vita_go2_control node...')
        
        # Signal stop event
        self._stop_event.set()
        
        # Cleanup components
        self._cleanup_components()
        
        # Stop all managed threads
        if hasattr(self, 'thread_manager'):
            self.thread_manager.stop_all_threads(timeout=10.0)
        
        # Call parent destroy
        super().destroy_node()
        self.get_logger().info('vita_go2_control node destroyed')


def main(args=None):
    rclpy.init(args=args)
    node = ControlNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
