# Go2 MCP Server Environment Configuration

The Go2 MCP Server now uses environment variables for configuration, making it easier to customize for different setups.

## Environment Variables

### Required Variables

- **`UNITREE_ROS2_SETUP_SH_PATH`**: Path to your unitree_ros2 setup.sh file
  - Default: `/home/lpigeon/unitree_ros2/setup.sh`
  - Example: `export UNITREE_ROS2_SETUP_SH_PATH="/home/yourusername/unitree_ros2/setup.sh"`

### Optional Variables

- **`USE_ROSBRIDGE`**: Enable rosbridge connection instead of direct ROS2
  - Default: `false`
  - Example: `export USE_ROSBRIDGE="true"`

- **`LOCAL_IP`**: Your local machine's IP address
  - Default: `192.168.50.90`
  - Example: `export LOCAL_IP="192.168.1.100"`

- **`ROSBRIDGE_IP`**: IP address of the rosbridge server
  - Default: `192.168.50.90`
  - Example: `export ROSBRIDGE_IP="192.168.1.200"`

- **`ROSBRIDGE_PORT`**: Port for rosbridge connection
  - Default: `9090`
  - Example: `export ROSBRIDGE_PORT="8080"`

## Usage Examples

### Method 1: Set environment variables before running
```bash
export UNITREE_ROS2_SETUP_SH_PATH="/home/yourusername/unitree_ros2/setup.sh"
export LOCAL_IP="192.168.1.100"
./go2_mcp_server.sh
```

### Method 2: Edit the go2_mcp_server.sh script
Modify the export statements in `go2_mcp_server.sh`:
```bash
export UNITREE_ROS2_SETUP_SH_PATH="/home/yourusername/unitree_ros2/setup.sh"
export LOCAL_IP="192.168.1.100"
```

### Method 3: Create a .env file (if supported)
Create a `.env` file in the server directory with:
```
UNITREE_ROS2_SETUP_SH_PATH=/home/yourusername/unitree_ros2/setup.sh
LOCAL_IP=192.168.1.100
USE_ROSBRIDGE=false
```

## Configuration Debugging

The server will print the current configuration when it starts:
```
[CONFIG] UNITREE_ROS2_SETUP_SH_PATH: /home/yourusername/unitree_ros2/setup.sh
[CONFIG] USE_ROSBRIDGE: False
[CONFIG] LOCAL_IP: 192.168.1.100
[CONFIG] ROSBRIDGE_IP: 192.168.50.90
[CONFIG] ROSBRIDGE_PORT: 9090
```

This helps you verify that the correct configuration is being used.
