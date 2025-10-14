#!/bin/bash
# Wrapper to launch vita_go2_control as a service

# Source ROS overlays
source /home/unitree/vlaa/3thrdparties/unitree_ros2/install/setup.bash
source /home/unitree/vlaa/ros2_ws/install/setup.bash

# Prefer Fast RTPS
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp

# Ensure log dir
mkdir -p /home/unitree/.ros/service_logs

# Launch
exec ros2 launch vita_go2_control control.launch.py >> /home/unitree/.ros/service_logs/vita_go2_control.log 2>&1
