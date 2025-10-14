#!/bin/bash
# Launch script for vita_go2_control with correct environment
source /home/unitree/vlaa/3thrdparties/unitree_ros2/install/setup.sh
source /home/unitree/vlaa/ros2_ws/install/setup.sh
ros2 launch vita_go2_control control.launch.py
