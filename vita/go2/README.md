# VITA Go2 Voice Control Application

This application provides voice-controlled robot control for the Unitree Go2 robot using the VITA server.

## Files

### Core Application Files

- **`go2_main.py`** - Main application entry point
- **`go2_common.py`** - Common utilities and Go2ROS class
- **`go2_ros_simple.py`** - Simplified ROS2 implementation for robot control
- **`setup_ros_env.py`** - ROS2 environment setup

### Example Files

- **`example_audioplayer.py`** - Example audio player implementation

## Features

- **Voice Control**: Continuous voice input streaming to VITA server
- **Robot Control**: ROS2-based robot control via wireless controller topic
- **Audio Playback**: Real-time audio response playback
- **Auto-reconnect**: Automatic reconnection to VITA server
- **Logging**: Comprehensive logging system

## Usage

### Basic Usage

```bash
cd /home/unitree/vlaa/vita/go2
python3 go2_main.py
```

### With Custom Server

```bash
python3 go2_main.py --server 192.168.1.100 --port 8081
```

### Command Line Options

- `--server, -s`: Server hostname or IP address (default: 127.0.0.1)
- `--port, -p`: Server port number (default: 8081)
- `--input-gain`: Input gain for microphone (0.1-1.0, default: 0.5)
- `--device`: Audio input device preference (default: blink500b2)
- `--output-device`: Audio output device preference (default: nomachine)
- `--save-recordings`: Enable saving audio recordings
- `--save-interval`: Recording save interval in seconds (default: 20)

## Robot Control

The application uses a simplified ROS2 implementation that:

- Publishes commands to `/wirelesscontroller` topic
- Uses proper `unitree_go/msg/WirelessController` message validation
- Supports movement controls with automatic stop commands
- Provides convenience methods for common robot actions

### Robot Control Methods

- `stand_up()` - Make the robot stand up
- `sit_down()` - Make the robot sit down
- `stretch()` - Make the robot stretch
- `shake_hands()` - Make the robot shake hands
- `show_love()` - Make the robot show love
- `pounce()` - Make the robot pounce
- `jump_forward()` - Make the robot jump forward
- `greet()` - Make the robot greet
- `dance()` - Make the robot dance
- `stop()` - Stop the robot

## Requirements

### Required

- **ROS2** - Robot Operating System 2
- **unitree_go** - Unitree Go2 robot message package
- **Python 3.8+**
- **Audio libraries**: pyaudio, simpleaudio, numpy, scipy

### Optional

- **librosa** - For audio resampling (fallback)

## Setup

1. Ensure ROS2 is properly installed and configured
2. Source the unitree workspace:
   ```bash
   source /home/unitree/vlaa/3thrdparties/unitree_ros2/install/setup.sh
   ```
3. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Robot Control Process

For the robot to actually move, you need to run the robot control process:

```bash
source /home/unitree/vlaa/3thrdparties/unitree_ros2/install/setup.sh
/home/unitree/vlaa/3thrdparties/unitree_ros2/install/unitree_ros2_example/bin/go2_sport_client
```

This process listens to the `/wirelesscontroller` topic and executes the commands on the robot.

## Logs

The application creates logs in the `logs/` directory:

- `Go2ROS.log` - Robot control operations
- `VITASocketIOClient.log` - Server communication
- `AudioRecorder.log` - Audio recording operations
- `RingBufferAudioPlayer.log` - Audio playback operations
- `received_text.txt` - Text responses from VITA server

## Architecture

The application uses a class-based architecture:

- **VITASocketIOClient**: Handles communication with VITA server
- **AudioRecorder**: Manages microphone input and audio streaming
- **RingBufferAudioPlayer**: Handles audio response playback
- **Go2ROS**: Provides robot control interface
- **Go2ROSSimple**: Simplified ROS2 implementation for robot control

## Troubleshooting

### Common Issues

1. **Robot not moving**: Ensure `go2_sport_client` is running
2. **Audio issues**: Check audio device configuration
3. **ROS2 errors**: Verify ROS2 workspace is properly sourced
4. **Connection issues**: Check VITA server connectivity

### Debug Mode

Enable debug logging by setting the log level:

```python
import logging
logging.getLogger('Go2ROS').setLevel(logging.DEBUG)
```
