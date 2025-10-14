#!/usr/bin/env python3
"""
VITA Go2 Client Application - Continuous Voice-Controlled Robot Interface

This application runs continuously, listening to microphone input and streaming it to
a VITA server. It receives text responses, audio feedback, and robot control commands
(tools) that can be executed on the Go2 robot.

Features:
- Continuous operation mode (always listening)
- Microphone audio input streaming
- Real-time text response streaming
- Live audio response playback (with buffering)
- Robot tool/command execution
- Bidirectional communication with VITA server
- Class-based architecture for better maintainability
- No X server required (headless operation)
- NoMachine audio output device support

Usage:
  python3 go2_main.py                          # Connect to localhost:8081
  python3 go2_main.py --server 192.168.1.100   # Connect to remote server
  python3 go2_main.py -s 192.168.1.100         # Connect to remote server (short form)
  python3 go2_main.py --port 8080              # Use custom port
  python3 go2_main.py -s 10.0.0.5 -p 9000      # Custom server and port
  
  Press Ctrl+C to stop the application
"""

import time
import argparse
import signal
import sys

# Import common functions and constants
from go2_common import (
    # Classes
    VITASocketIOClient, AudioRecorder, RingBufferAudioPlayer, Go2ROS,
    
    # Constants
    SAMPLE_RATE, INPUT_GAIN, INPUT_DEVICE_INDEX, OUTPUT_DEVICE_INDEX,
    RECORDING_SAVE_ENABLED, RECORDING_SAVE_INTERVAL,
    
    # Audio availability flags
    AUDIO_PLAYBACK_AVAILABLE, AUDIO_RECORDING_AVAILABLE,
    
    # Functions
    list_available_devices, list_available_speakers, find_and_test_nomachine_device,
    get_class_logger
)

# Global variables for cleanup
_go2_ros_instance = None

# Initialize logger for main application
logger = get_class_logger('Go2Main')

def signal_handler(signum, frame):
    """Handle shutdown signals gracefully."""
    logger.warning(f"⚠️ Received signal {signum}, shutting down gracefully...")
    if _go2_ros_instance:
        _go2_ros_instance.cleanup()
    sys.exit(0)

# Register signal handlers
signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

# ============================================================================
# Main Functions
# ============================================================================

def process_tool_commands(client, go2_ros):
    """Process any pending tool commands from the client."""
    if hasattr(client, 'received_data') and client.received_data.get('tool_results'):
        tool_results = client.received_data['tool_results']
        if tool_results:
            logger.info(f"🤖 Processing {len(tool_results)} tool command(s)...")
            
            for tool_result in tool_results:
                tool_name = tool_result.get('tool_name', tool_result.get('name', 'unknown'))
                logger.info(f"🔧 Executing tool: {tool_name}")
                
                # Execute the tool command using Go2ROS
                success, message = go2_ros.execute_tool_command(tool_result)
                
                if success:
                    logger.info(f"✅ Tool '{tool_name}' executed successfully: {message}")
                else:
                    logger.error(f"❌ Tool '{tool_name}' failed: {message}")
                
                # Clear processed tool results
                client.received_data['tool_results'] = []

def main(server='127.0.0.1', port=8081):
    """Run VITA Go2 voice control application continuously using new classes.
    
    Args:
        server (str, optional): Server hostname or IP address. Defaults to '127.0.0.1'.
        port (int, optional): Server port number. Defaults to 8081.
    """
    global _go2_ros_instance
    
    # Initialize class instances
    client = VITASocketIOClient()
    recorder = AudioRecorder(
        input_gain=INPUT_GAIN, 
        save_enabled=RECORDING_SAVE_ENABLED, 
        save_interval=RECORDING_SAVE_INTERVAL
    )
    audio_player = RingBufferAudioPlayer(buffer_size_seconds=50, output_device_index=OUTPUT_DEVICE_INDEX)  # 50 seconds buffer (10x larger)
    go2_ros = Go2ROS()  # Initialize ROS2 interface for robot control
    _go2_ros_instance = go2_ros  # Store global reference for signal handler
    
    # Connect audio player and recorder to client
    client.set_audio_player(audio_player)
    client.set_audio_recorder(recorder)
    
    try:
        server_url = f'http://{server}:{port}'
        logger.info("="*80)
        logger.info("🚀 VITA Go2 Voice Control Application - Continuous Mode (Class-based)")
        logger.info("="*80)
        
        # List available devices first
        logger.info("🔍 Checking audio devices...")
        list_available_devices()
        list_available_speakers()
        
        # Setup audio recorder
        device_preference = 'blink500b2' if INPUT_DEVICE_INDEX == 'blink500b2' else 'default'
        if not recorder.find_and_setup_device(device_preference):
            logger.error("❌ Cannot setup audio input device. Exiting...")
            return
        
        # Setup audio output device (NoMachine)
        if OUTPUT_DEVICE_INDEX == 'nomachine':
            logger.info("🔊 Setting up NoMachine audio output device...")
            result = find_and_test_nomachine_device()
            if result[0] is None:
                logger.warning("⚠️ Cannot access NoMachine audio device, using default output device")
            else:
                output_device_index, output_sample_rate = result
                logger.info(f"🔊 Using NoMachine audio device (Index: {output_device_index}) at {output_sample_rate}Hz")
                audio_player.output_device_index = output_device_index
        
        # Auto-reconnect loop
        first_connection = True
        threads_started = False
        
        while True:
            try:
                if not first_connection:
                    logger.info(f"🔄 Attempting to reconnect to {server_url}...")
                else:
                    logger.info(f"🔌 Connecting to VITA server at {server_url}...")
                    first_connection = False
                
                client.connect(server_url)
                logger.info("✅ Connected successfully!")
                
                # Start threads only on first connection
                if not threads_started:
                    logger.info("="*80)
                    logger.info("💬 Application is now running continuously")
                    logger.info("🎤 Recording thread: Continuously streams microphone audio to server")
                    logger.info("🔊 Playback thread: Continuously plays audio responses from server")
                    logger.info("🔄 Auto-reconnect: Will retry connection every 1 second if disconnected")
                    logger.info("⌨️  Press Ctrl+C to stop")
                    logger.info("="*80)
                    
                    # Show recording save status
                    if RECORDING_SAVE_ENABLED:
                        logger.info(f"💾 Audio files will be saved every {RECORDING_SAVE_INTERVAL} seconds")
                    else:
                        logger.info("💾 Audio recording save is disabled")
                    
                    logger.info("🔊 Starting continuous audio threads...")
                    
                    # Start audio player
                    if AUDIO_PLAYBACK_AVAILABLE:
                        audio_player.start()
                    
                    # Start recording
                    if AUDIO_RECORDING_AVAILABLE:
                        if recorder.start_recording():
                            logger.info("🎤 Recording started successfully")
                        else:
                            logger.error("❌ Failed to start recording")
                    
                    threads_started = True
                else:
                    logger.info("🔄 Reconnected successfully!")
                
                # Keep the application running while connected
                try:
                    while True:
                        # Check if connection is lost
                        if client.connection_lost:
                            logger.warning("🔌 Connection lost, attempting to reconnect...")
                            break
                        
                        # Read audio chunk and stream to server
                        audio_data = recorder.read_audio_chunk()
                        if audio_data and client.sio.connected:
                            client.emit_audio_stream(audio_data, recorder.server_sample_rate)
                            logger.info(f"🎤 Sent audio chunk #{client.audio_stream_count} to server ({len(audio_data)} samples)")
                        
                        # Process any pending tool commands
                        process_tool_commands(client, go2_ros)
                        
                        time.sleep(0.1)  # Small delay to prevent excessive CPU usage
                        
                except KeyboardInterrupt:
                    raise KeyboardInterrupt
                    
            except KeyboardInterrupt:
                raise KeyboardInterrupt
            except Exception as e:
                logger.error(f"❌ Connection failed: {e}")
                logger.info("🔄 Retrying in 1 second...")
                time.sleep(1)
                continue
        
    except KeyboardInterrupt:
        logger.warning("⚠️  Keyboard interrupt received")
        logger.info("🛑 Stopping application...")
    except Exception as e:
        logger.error(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # Stop all components
        logger.info("🔊 Stopping all audio components...")
        
        # Stop audio player and verify it's stopped
        audio_player.stop()
        if audio_player.is_running():
            logger.warning("⚠️ Warning: Audio player is still running after stop() call")
        else:
            logger.info("✅ Audio player stopped successfully")
        
        recorder.stop_recording()
        client.disconnect()
        logger.info("🔌 Disconnected from server")
        
        # Clean up Go2ROS resources
        go2_ros.cleanup()
        logger.info("🤖 Go2ROS cleanup completed")
        
        logger.info("👋 Goodbye!")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="VITA Go2 Voice Control Application - Continuous Mode",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 go2_main.py                          # Connect to localhost:8081
  python3 go2_main.py --server 192.168.1.100   # Connect to remote server
  python3 go2_main.py -s 192.168.1.100         # Connect to remote server (short form)
  python3 go2_main.py --port 8080              # Use custom port
  python3 go2_main.py -s 10.0.0.5 -p 9000      # Custom server and port
        """
    )
    
    parser.add_argument(
        '--server', '-s',
        type=str,
        default='10.1.101.37',
        help='Server hostname or IP address (default: 10.1.101.37)'
    )
    
    parser.add_argument(
        '--port', '-p',
        type=int,
        default=8081,
        help='Server port number (default: 8081)'
    )
    
    parser.add_argument(
        '--input-gain',
        type=float,
        default=0.5,
        help='Input gain for microphone (0.1-1.0, default: 0.5)'
    )
    
    parser.add_argument(
        '--device',
        choices=['default', 'blink500b2'],
        default='blink500b2',
        help='Audio input device preference (default: blink500b2)'
    )
    
    parser.add_argument(
        '--output-device',
        choices=['default', 'nomachine'],
        default='nomachine',
        help='Audio output device preference (default: nomachine)'
    )
    
    parser.add_argument(
        '--save-recordings',
        action='store_true',
        help='Enable saving audio recordings (default: disabled)'
    )
    
    parser.add_argument(
        '--no-save-recordings',
        action='store_true',
        help='Disable saving audio recordings (default: disabled)'
    )
    
    parser.add_argument(
        '--save-interval',
        type=int,
        default=20,
        help='Recording save interval in seconds (default: 20)'
    )
    
    args = parser.parse_args()
    
    # Update global constants based on command line arguments
    INPUT_GAIN = args.input_gain
    INPUT_DEVICE_INDEX = args.device
    OUTPUT_DEVICE_INDEX = args.output_device
    RECORDING_SAVE_ENABLED = args.save_recordings and not args.no_save_recordings
    RECORDING_SAVE_INTERVAL = args.save_interval
    
    logger.info(f"🔧 Configuration:")
    logger.info(f"   Server: {args.server}:{args.port}")
    logger.info(f"   Input Gain: {INPUT_GAIN:.1f} ({INPUT_GAIN*100:.0f}% of original level)")
    logger.info(f"   Input Device: {INPUT_DEVICE_INDEX}")
    logger.info(f"   Output Device: {OUTPUT_DEVICE_INDEX}")
    logger.info(f"   Save Recordings: {'Yes' if RECORDING_SAVE_ENABLED else 'No'}")
    if RECORDING_SAVE_ENABLED:
        logger.info(f"   Save Interval: {RECORDING_SAVE_INTERVAL} seconds")
    
    main(server=args.server, port=args.port)
