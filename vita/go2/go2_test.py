#!/usr/bin/env python3
"""
VITA Go2 Client Application - Voice-Controlled Robot Interface Test Suite

This application connects to a VITA server and enables voice-controlled robot commands.
It streams audio input to the server and receives text responses, audio feedback, and
robot control commands (tools) that can be executed on the Go2 robot.

Features:
- Audio input streaming for voice commands
- Real-time text response streaming
- Audio response playback
- Robot tool/command execution
- Bidirectional communication with VITA server
- Multiple test cases support
- Class-based architecture for better maintainability
- No X server required (headless operation)
- NoMachine audio output device support

Usage:
  python3 go2_test.py                                    # Run default test (who-are-you)
  python3 go2_test.py --test who-are-you                 # Run specific test case
  python3 go2_test.py --test sit-down                    # Run specific test case
  python3 go2_test.py --test stand-up                    # Run specific test case
  python3 go2_test.py --test who-are-you sit-down stand-up # Run multiple test cases
  python3 go2_test.py --all                              # Run all available test cases
  python3 go2_test.py --server 192.168.1.100             # Connect to remote server
  python3 go2_test.py -s 192.168.1.100 -p 8080           # Connect to remote server (short form)
"""

import time
import argparse

# Import common functions and constants
from go2_common import (
    # Classes
    VITASocketIOClient, RingBufferAudioPlayer, Go2ROS,
    
    # Audio availability flags
    AUDIO_PLAYBACK_AVAILABLE,
    
    # Constants
    SAMPLE_RATE, CHUNK_DURATION, CHUNK_SIZE, OUTPUT_DEVICE_INDEX,
    
    # Functions
    load_asset_audio, save_received_text, save_received_audio, 
    list_available_devices, list_available_speakers, find_and_test_nomachine_device
)

# ============================================================================
# Audio Playback Management
# ============================================================================

# Audio playback using ring buffer (consistent with main application)
audio_player = RingBufferAudioPlayer(buffer_size_seconds=50, output_device_index=OUTPUT_DEVICE_INDEX)  # 50 seconds buffer (10x larger than original 5s)

def start_audio_thread():
    """Start the audio playback thread using ring buffer."""
    audio_player.start()

def stop_audio_thread():
    """Stop the audio playback thread using ring buffer."""
    audio_player.stop()

# ============================================================================
# Test Case Functions
# ============================================================================

def run_test_case_with_client(test_name, audio_filename, client):
    """Run a specific test case with the given audio file using new client class."""
    print(f"\n🤖 Running test case: {test_name}")
    print("=" * 60)
    
    # Initialize Go2ROS for robot control
    go2_ros = Go2ROS()
    
    if AUDIO_PLAYBACK_AVAILABLE:
        print("🔊 Live audio streaming enabled (ring buffer)")
        start_audio_thread()
    else:
        print("⚠️  Audio playback disabled (simpleaudio not installed)")
    
    # Use new client or legacy global data
    if client:
        client.clear_received_data()
        received_data = client.received_data
        last_data_time = client.last_data_time
        
        # Audio response handler is now automatically handled by the connected audio player
    else:
        # Fallback to legacy approach
        from go2_common import clear_received_data, received_data, last_data_time
        clear_received_data()
    
    # Stream audio input
    print(f"🎵 Streaming audio input: {audio_filename}")
    audio_data, audio_sample_rate = load_asset_audio(audio_filename)
    if audio_data is None:
        print(f"❌ Could not load asset audio: {audio_filename}")
        return False
    
    # Stream audio in chunks
    chunk_size = len(audio_data) // 4
    print(f"   Audio: {len(audio_data)} samples at {audio_sample_rate} Hz")
    
    for i in range(4):
        start_idx = i * chunk_size
        end_idx = start_idx + chunk_size if i < 3 else len(audio_data)
        chunk = audio_data[start_idx:end_idx]
        
        if client:
            client.emit_audio_stream(chunk, audio_sample_rate)
        else:
            # Fallback to legacy approach
            from go2_common import sio
            sio.emit('audio_stream', {
                'audio': chunk,
                'audio_sample_rate': audio_sample_rate
            })
        time.sleep(0.4)
        print(f"   Sent audio chunk {i+1}/4: {len(chunk)} samples")

    # Wait for text and audio responses
    if client:
        success = client.wait_for_responses(inactivity_timeout=15)  # Increased timeout for tool execution
    else:
        # Fallback to legacy approach
        from go2_common import wait_for_responses
        success = wait_for_responses(inactivity_timeout=15)  # Increased timeout for tool execution
    
    # Display results
    print(f"\n📊 Test Case '{test_name}' Results:")
    print(f"   Text response: {len(received_data['complete_text'])} characters")
    print(f"   Audio response: {len(received_data['complete_audio'])} samples")
    print(f"   Robot commands: {len(received_data.get('tool_results', []))}")
    print(f"   Status: {'✅ Success' if success else '⚠️ Timeout'}")
    
    
    if received_data['complete_text']:
        print(f"\n💬 Text Response:")
        print(f"   {received_data['complete_text']}")
    
    if received_data.get('tool_results'):
        print(f"\n🤖 Robot Commands Received:")
        for tool_result in received_data['tool_results']:
            tool_name = tool_result.get('tool_name', 'unknown')
            message = tool_result.get('message', 'N/A')
            print(f"   • {tool_name}: {message}")
        
        # Execute tool commands using Go2ROS
        print(f"\n🔧 Executing {len(received_data['tool_results'])} robot command(s)...")
        for tool_result in received_data['tool_results']:
            tool_name = tool_result.get('tool_name', 'unknown')
            print(f"🤖 Executing: {tool_name}")
            
            # Execute the tool command
            success, message = go2_ros.execute_tool_command(tool_result)
            
            if success:
                print(f"✅ Command '{tool_name}' executed successfully: {message}")
            else:
                print(f"❌ Command '{tool_name}' failed: {message}")
    else:
        print(f"\n⚠️ No tool results found in received_data: {received_data}")
    
    # Note: Audio is played in real-time via dedicated playback thread
    
    # Wait for all audio to be played (both buffer empty and no audio currently playing)
    if AUDIO_PLAYBACK_AVAILABLE:
        print("\n⏳ Waiting for audio playback to complete...")
        while not audio_player.is_empty() or audio_player.is_playing_audio():
            time.sleep(1)  # Check more frequently for better responsiveness
        print("✅ Audio playback complete")

    # Save responses with test case name
    save_received_text(f"vita_text_response_{test_name}.txt")
    save_received_audio(f"vita_audio_response_{test_name}.wav")
    
    return success

def show_audio_system_status():
    """Show the current audio system status and capabilities."""
    print("\n🔊 Audio System Status:")
    print("=" * 50)
    print(f"   Audio Playback Available: {'✅ Yes' if AUDIO_PLAYBACK_AVAILABLE else '❌ No'}")
    print(f"   Sample Rate: {SAMPLE_RATE} Hz")
    print(f"   Chunk Duration: {CHUNK_DURATION} seconds")
    print(f"   Chunk Size: {CHUNK_SIZE} samples")
    print("=" * 50)

# ============================================================================
# Main Functions
# ============================================================================

def main(server='127.0.0.1', port=8081, test_cases=None, list_devices=False, list_speakers=False, show_status=False):
    """Run VITA Go2 voice control application using new classes.
    
    Args:
        server (str, optional): Server hostname or IP address. Defaults to '127.0.0.1'.
        port (int, optional): Server port number. Defaults to 8081.
        test_cases (list, optional): List of test cases to run. Defaults to None (runs default).
        list_devices (bool, optional): List available audio input devices and exit.
        list_speakers (bool, optional): List available audio output devices and exit.
        show_status (bool, optional): Show audio system status and exit.
    """
    # Initialize class instances
    client = VITASocketIOClient()
    
    # Connect audio player to client for audio response playback
    client.set_audio_player(audio_player)
    
    try:
        # Handle status and device listing options
        if show_status:
            show_audio_system_status()
            return
        
        if list_devices:
            print("🎤 Listing available audio input devices...")
            list_available_devices()
            return
        
        if list_speakers:
            print("🔊 Listing available audio output devices...")
            list_available_speakers()
            return
        
        # Setup audio output device (NoMachine)
        if OUTPUT_DEVICE_INDEX == 'nomachine':
            print("\n🔊 Setting up NoMachine audio output device...")
            result = find_and_test_nomachine_device()
            if result[0] is None:
                print("⚠️ Cannot access NoMachine audio device, using default output device")
            else:
                output_device_index, output_sample_rate = result
                print(f"🔊 Using NoMachine audio device (Index: {output_device_index}) at {output_sample_rate}Hz")
                audio_player.output_device_index = output_device_index
        
        server_url = f'http://{server}:{port}'
        print("="*80)
        print("🚀 VITA Go2 Voice Control Application - Test Suite (Class-based)")
        print("="*80)
        print(f"🔌 Connecting to VITA server at {server_url}...")
        client.connect(server_url)
        print("✅ Connected successfully!")
        
        # Define available test cases
        available_tests = {
            "who-are-you": "luvvoice-who-are-you.wav",
            "sit-down": "luvvoice-sit-down-please.wav",
            "stand-up": "luvvoice-standup-please.wav"
        }
        
        # Show test case information
        print(f"\n📋 Available Test Cases:")
        test_case_numbers = {'who-are-you': '1', 'sit-down': '2', 'stand-up': '3'}
        for test_name, audio_file in available_tests.items():
            number = test_case_numbers.get(test_name, '')
            print(f"   • {test_name} ({number}): {audio_file}")
        print()
        
        # Determine which test cases to run
        if test_cases is None:
            # Run default test case for backward compatibility
            test_cases = ["who-are-you"]
        
        # Run the specified test cases
        results = []
        for test_name in test_cases:
            if test_name in available_tests:
                audio_file = available_tests[test_name]
                print(f"\n{'='*80}")
                print(f"🧪 Starting Test Case: {test_name}")
                print(f"{'='*80}")
                
                success = run_test_case_with_client(test_name, audio_file, client)
                results.append((test_name, success))
                
                # Small delay between test cases
                if len(test_cases) > 1:
                    print(f"\n⏳ Waiting 2 seconds before next test case...")
                    time.sleep(2)
            else:
                print(f"❌ Unknown test case: {test_name}")
                print(f"Available test cases: {', '.join(available_tests.keys())}")
                results.append((test_name, False))
        
        # Display final results
        print("\n" + "="*80)
        print("📊 TEST SUITE RESULTS")
        print("="*80)
        for test_name, success in results:
            status = "✅ PASSED" if success else "❌ FAILED"
            print(f"   {test_name}: {status}")
        
        print("\n💾 Responses saved to:")
        for test_name, _ in results:
            print(f"   - vita_text_response_{test_name}.txt")
            print(f"   - vita_audio_response_{test_name}.wav")
        print("🔊 Audio was also played in real-time")
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Keyboard interrupt received (Ctrl+C)")
        print("🛑 Stopping test...")
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # Stop audio playback thread and verify it's stopped
        print("🔊 Stopping audio components...")
        stop_audio_thread()
        
        if audio_player.is_running():
            print("⚠️ Warning: Audio player is still running after stop() call")
        else:
            print("✅ Audio player stopped successfully")
        
        client.disconnect()
        print("🔌 Disconnected from server")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="VITA Go2 Voice Control Application - Test Suite",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 go2_test.py                                    # Run default test (who-are-you)
  python3 go2_test.py --test who-are-you                 # Run specific test case
  python3 go2_test.py --test sit-down                    # Run specific test case
  python3 go2_test.py --test stand-up                    # Run specific test case
  python3 go2_test.py --test 1                           # Run test case 1 (who-are-you)
  python3 go2_test.py --test 2                           # Run test case 2 (sit-down)
  python3 go2_test.py --test 3                           # Run test case 3 (stand-up)
  python3 go2_test.py --test 1 2 3                       # Run all test cases
  python3 go2_test.py --test who-are-you sit-down stand-up # Run multiple test cases
  python3 go2_test.py --all                              # Run all available test cases
  python3 go2_test.py --server 192.168.1.100             # Connect to remote server
  python3 go2_test.py -s 192.168.1.100 -p 8080           # Connect to remote server (short form)
  python3 go2_test.py --list-devices                     # List available audio input devices
  python3 go2_test.py --list-speakers                    # List available audio output devices
  python3 go2_test.py --status                           # Show audio system status
        """
    )
    
    parser.add_argument(
        '--server', '-s',
        type=str,
        default='127.0.0.1',
        help='Server hostname or IP address (default: 127.0.0.1)'
    )
    
    parser.add_argument(
        '--port', '-p',
        type=int,
        default=8081,
        help='Server port number (default: 8081)'
    )
    
    parser.add_argument(
        '--test', '-t',
        nargs='+',
        choices=['who-are-you', 'sit-down', 'stand-up', '1', '2', '3'],
        help='Test case(s) to run. Available: who-are-you, sit-down, stand-up, 1, 2, 3'
    )
    
    parser.add_argument(
        '--all', '-a',
        action='store_true',
        help='Run all available test cases'
    )
    
    parser.add_argument(
        '--list-devices',
        action='store_true',
        help='List available audio input devices and exit'
    )
    
    parser.add_argument(
        '--list-speakers',
        action='store_true',
        help='List available audio output devices and exit'
    )
    
    parser.add_argument(
        '--status',
        action='store_true',
        help='Show audio system status and exit'
    )
    
    parser.add_argument(
        '--output-device',
        choices=['default', 'nomachine'],
        default='nomachine',
        help='Audio output device preference (default: nomachine)'
    )
    
    args = parser.parse_args()
    
    # Determine test cases to run
    test_cases = None
    if args.all:
        test_cases = ['who-are-you', 'sit-down', 'stand-up']
    elif args.test:
        # Convert numbers to test case names
        test_case_mapping = {
            '1': 'who-are-you',
            '2': 'sit-down',
            '3': 'stand-up'
        }
        test_cases = []
        for test in args.test:
            if test in test_case_mapping:
                test_cases.append(test_case_mapping[test])
            else:
                test_cases.append(test)
    
    # Update global constants based on command line arguments
    OUTPUT_DEVICE_INDEX = args.output_device
    
    main(server=args.server, port=args.port, test_cases=test_cases, 
         list_devices=args.list_devices, list_speakers=args.list_speakers, 
         show_status=args.status)
