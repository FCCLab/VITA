#!/bin/bash

# Choose WebRTC mode:
# LIVESTREAM=1 -> WebRTC over public networks
# LIVESTREAM=2 -> WebRTC over local/private networks
export LIVESTREAM=2

# If remote over the Internet, set your server's public IP:
export PUBLIC_IP=0.0.0.0

# If your task uses cameras or you want a rendered viewport, keep this on:
export ENABLE_CAMERAS=1

# Run any Lab script; example:
# ./isaaclab.sh -p scripts/tutorials/00_sim/log_time.py --headless
# ./isaaclab.sh -p scripts/demos/quadrupeds.py --headless

cd /workspace/isaac-go2-ros2
source /opt/ros/humble/setup.bash
/workspace/isaaclab/_isaac_sim/python.sh isaac_go2_ros2.py

# cd /workspace/isaac-go2-ros2 && source /opt/ros/humble/setup.bash && export ENABLE_CAMERAS=1 && timeout 60 /workspace/isaaclab/_isaac_sim/python.sh isaac_go2_ros2.py --livestream 2 --enable_cameras

# cd /workspace/isaac-go2-ros2 && source /opt/ros/humble/setup.bash && export ENABLE_CAMERAS=1 && /workspace/isaaclab/_isaac_sim/python.sh isaac_go2_ros2.py

# ./isaaclab.sh -p ../isaac-go2-ros2/isaac_go2_ros2.py
