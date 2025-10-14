# VITA Go2 Voice Control Application

This application provides voice-controlled robot control for the Unitree Go2 robot using the VITA server.

## Files

### Core Application Files

- **`go2_main.py`** - Main application entry point
- **`go2_common.py`** - Common utilities and Go2ROS class
- **`go2_ros_simple.py`** - Simplified ROS2 implementation for robot control
- **`setup_ros_env.py`** - ROS2 environment setup

### Service Management Files

- **`go2_service.sh`** - Service installation and management script
- **`vita-go2.service`** - Systemd service configuration
- **`start_vita_go2.sh`** - Startup script with proper environment setup
- **`vita-go2-logrotate.conf`** - Log rotation configuration

### Example Files

- **`example_audioplayer.py`** - Example audio player implementation

## Features

- **Voice Control**: Continuous voice input streaming to VITA server
- **Robot Control**: ROS2-based robot control via wireless controller topic
- **Audio Playback**: Real-time audio response playback
- **Auto-reconnect**: Automatic reconnection to VITA server
- **Structured Logging**: Comprehensive logging system with multiple log files
- **Service Management**: Systemd service for automatic startup and management
- **Log Rotation**: Automatic log rotation to manage disk space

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

## Service Management

The application can be run as a systemd service for automatic startup and management.

### Quick Service Setup

```bash
# Install and start the service
sudo ./go2_service.sh

# Check service status
sudo ./go2_service.sh status

# Uninstall the service
sudo ./go2_service.sh uninstall
```

### Service Management Commands

```bash
# Systemd commands
sudo systemctl start vita-go2      # Start the service
sudo systemctl stop vita-go2       # Stop the service
sudo systemctl restart vita-go2    # Restart the service
sudo systemctl status vita-go2     # Check service status
sudo systemctl enable vita-go2     # Enable service on boot
sudo systemctl disable vita-go2    # Disable service on boot
```

### Service Features

- **Automatic Startup**: Service starts automatically on system boot
- **Auto-restart**: Automatically restarts on failure
- **Proper Environment**: ROS2 environment automatically sourced
- **Structured Logging**: Logs to both files and systemd journal
- **Log Rotation**: Automatic daily log rotation with compression
- **Resource Limits**: Memory and file descriptor limits for stability
- **Security**: Runs with restricted permissions as `unitree` user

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

## Logging

The application uses structured logging with multiple log files and systemd journal integration.

### Log Files

Located in the `logs/` directory:

- **`Go2Main.log`** - Main application logs (startup, configuration, status)
- **`Go2ROS.log`** - Robot control operations and commands
- **`VITASocketIOClient.log`** - Server communication and network events
- **`AudioRecorder.log`** - Audio recording operations and device management
- **`RingBufferAudioPlayer.log`** - Audio playback operations
- **`received_text.txt`** - Text responses from VITA server
- **`ros/`** - ROS2 specific logs

### Log Levels

- **INFO**: General information and status updates
- **WARNING**: Non-critical issues and warnings
- **ERROR**: Errors and failures
- **DEBUG**: Detailed debugging information

### Viewing Logs

#### Application Log Files
```bash
# Follow main application logs
tail -f logs/Go2Main.log

# Follow robot control logs
tail -f logs/Go2ROS.log

# Follow all application logs
tail -f logs/*.log

# Search for errors
grep -i error logs/*.log
```

#### Systemd Journal (Service Logs)
```bash
# Follow service logs in real-time
journalctl -u vita-go2 -f

# View recent logs
journalctl -u vita-go2 -n 50

# View logs from today
journalctl -u vita-go2 --since today

# View logs from specific time
journalctl -u vita-go2 --since "2024-01-01 10:00:00"
```

### Log Rotation

Logs are automatically rotated daily with:
- **Retention**: 7 days for application logs, 3 days for ROS logs
- **Compression**: Old logs are compressed to save space
- **Permissions**: Maintained as `unitree:unitree` with 644 permissions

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
5. **Service won't start**: Check service status and logs
6. **Permission errors**: Ensure proper file permissions for logs directory

### Service Troubleshooting

#### Service Won't Start
```bash
# Check service status
sudo systemctl status vita-go2

# View service logs
journalctl -u vita-go2 -n 50

# Check if ROS environment is available
source /home/unitree/vlaa/3thrdparties/unitree_ros2/install/setup.sh
```

#### Connection Issues
```bash
# Verify server is running
curl http://10.1.101.37:8081

# Check network connectivity
ping 10.1.101.37

# Review network logs
tail -f logs/VITASocketIOClient.log
```

#### Audio Issues
```bash
# Check audio device availability
python3 -c "import pyaudio; p = pyaudio.PyAudio(); print([p.get_device_info_by_index(i)['name'] for i in range(p.get_device_count())])"

# Review audio logs
tail -f logs/AudioRecorder.log
```

#### ROS Issues
```bash
# Check ROS environment
source /home/unitree/vlaa/3thrdparties/unitree_ros2/install/setup.sh
ros2 topic list

# Check ROS2 daemon
ros2 daemon status

# Review ROS logs
tail -f logs/ros/*.log
```

### Debug Mode

Enable debug logging by setting the log level:

```python
import logging
logging.getLogger('Go2ROS').setLevel(logging.DEBUG)
```

### Service Health Monitoring

```bash
# Check if service is running
systemctl is-active vita-go2

# Monitor resource usage
systemctl show vita-go2 --property=MemoryCurrent,CPUUsageNSec

# Check service health
systemctl status vita-go2 --no-pager
```
