#!/bin/bash
# VITA Go2 Service Startup Script
# This script ensures proper environment setup before starting the application

set -e

# Set script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Create log directories with proper permissions
mkdir -p logs/ros
chmod 755 logs
chmod 755 logs/ros

# Source ROS2 environment
source /home/unitree/vlaa/3thrdparties/unitree_ros2/install/setup.sh

# Set logging environment variables
export PYTHONUNBUFFERED=1
export LOG_LEVEL=INFO
export LOG_DIR="$SCRIPT_DIR/logs"

# Start the application
exec /usr/bin/python3 "$SCRIPT_DIR/go2_main.py" --server 10.1.101.37 --port 8081
