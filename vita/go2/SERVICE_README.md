# VITA Go2 Service Management

This document explains how to install, configure, and manage the VITA Go2 voice control application as a systemd service.

## Quick Start

### Install the Service (Enabled by Default)
```bash
sudo ./go2_service.sh
```

**Note**: The service is automatically enabled to start on boot after installation.

### Uninstall the Service
```bash
sudo ./go2_service.sh uninstall
```

### Check Service Status
```bash
sudo ./go2_service.sh status
```

## Service Management Commands

### Basic Service Control
```bash
# Start the service
sudo systemctl start vita-go2

# Stop the service
sudo systemctl stop vita-go2

# Restart the service
sudo systemctl restart vita-go2

# Check service status
sudo systemctl status vita-go2

# Enable service on boot
sudo systemctl enable vita-go2

# Disable service on boot
sudo systemctl disable vita-go2
```

### Viewing Logs
```bash
# Follow logs in real-time
journalctl -u vita-go2 -f

# View recent logs
journalctl -u vita-go2 --since today

# View last 50 lines
journalctl -u vita-go2 -n 50

# View logs with timestamps
journalctl -u vita-go2 --since "2024-01-01" --until "2024-01-02"
```

## Configuration

### Service Configuration
The service configuration is stored in `/etc/systemd/system/vita-go2.service`. You can edit this file to modify:

- Server host and port
- Audio device settings
- Environment variables
- Resource limits
- Security settings

### Application Configuration
Edit `service_config.conf` to customize the application behavior:

```bash
nano service_config.conf
```

After making changes, reload and restart the service:
```bash
sudo systemctl daemon-reload
sudo systemctl restart vita-go2
```

## Troubleshooting

### Service Won't Start
1. Check service status:
   ```bash
   sudo systemctl status vita-go2
   ```

2. Check logs for errors:
   ```bash
   journalctl -u vita-go2 --since "10 minutes ago"
   ```

3. Verify file permissions:
   ```bash
   ls -la /home/unitree/vlaa/vita/go2/
   ```

### Audio Issues
1. Check if audio devices are available:
   ```bash
   python3 go2_main.py --list-devices
   python3 go2_main.py --list-speakers
   ```

2. Test audio manually:
   ```bash
   python3 go2_main.py --server 10.1.101.37
   ```

### Network Issues
1. Check if the server is reachable:
   ```bash
   curl -I http://10.1.101.37:8081
   ```

2. Check network connectivity:
   ```bash
   ping 10.1.101.37
   ```

## Service Details

### Automatic Startup
The service is **automatically enabled** during installation, which means:
- ✅ Service starts automatically when the system boots
- ✅ Service restarts automatically if it crashes
- ✅ Service runs continuously in the background
- ✅ No manual intervention required after installation

### Service File Location
- Service file: `/etc/systemd/system/vita-go2.service`
- Configuration: `/home/unitree/vlaa/vita/go2/service_config.conf`
- Logs: `journalctl -u vita-go2`

### User and Permissions
- Runs as user: `unitree`
- Working directory: `/home/unitree/vlaa/vita/go2`
- Logs directory: `/home/unitree/vlaa/vita/go2/logs`
- ROS logs directory: `/home/unitree/vlaa/vita/go2/logs/ros`
- Recordings directory: `/home/unitree/vlaa/vita/go2/recordings`

### Environment Variables
The service runs with the following environment variables for headless operation:
- `DISPLAY=:0`
- `SDL_VIDEODRIVER=dummy`
- `PYGAME_HIDE_SUPPORT_PROMPT=1`
- `MPLBACKEND=Agg`
- `QT_QPA_PLATFORM=offscreen`
- `ALSA_CARD=0`
- `ALSA_DEVICE=0`
- `PULSE_RUNTIME_PATH=/tmp/pulse-runtime`
- `ROS_LOG_DIR=/home/unitree/vlaa/vita/go2/logs/ros`
- `ROS_HOME=/home/unitree/vlaa/vita/go2/logs/ros`

### Resource Limits
- Memory limit: 1GB
- File descriptor limit: 65536
- Automatic restart on failure
- Restart delay: 5 seconds

## Security Features

The service runs with the following security restrictions:
- `NoNewPrivileges=true`
- `PrivateTmp=true`
- `ProtectSystem=strict`
- `ProtectHome=read-only`
- Limited write access to specific directories only

## Monitoring

### Health Check
You can create a simple health check script:

```bash
#!/bin/bash
# health_check.sh
if systemctl is-active --quiet vita-go2; then
    echo "Service is running"
    exit 0
else
    echo "Service is not running"
    exit 1
fi
```

### Log Rotation
Systemd automatically handles log rotation. Logs are stored in the journal and can be configured in `/etc/systemd/journald.conf`.

## Support

For issues or questions:
1. Check the service logs first
2. Verify the configuration
3. Test the application manually
4. Check system resources and permissions
