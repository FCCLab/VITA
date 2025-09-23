#!/bin/bash

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

cd "$SCRIPT_DIR/../3thrdparties/unitree-go2-mcp-server"

# Set environment variables (customize these for your setup)
export UNITREE_ROS2_SETUP_SH_PATH="$SCRIPT_DIR/../3thrdparties/unitree_ros2/install/setup.sh"
export USE_ROSBRIDGE="false"
export LOCAL_IP="192.168.50.90"
export ROSBRIDGE_IP="192.168.50.90"
export ROSBRIDGE_PORT="9090"

# Function to handle cleanup
cleanup() {
    echo "Shutting down server..."
    # Kill any child processes
    jobs -p | xargs -r kill -9
    exit 0
}

# Set up signal handlers
trap cleanup SIGINT SIGTERM

echo "Starting Go2 MCP Server..."
echo "Press Ctrl+C to stop"

# Run the process with better signal handling
uvx mcpo --port 20101 -- uv run server.py &
SERVER_PID=$!

# Wait for the server process
wait $SERVER_PID
