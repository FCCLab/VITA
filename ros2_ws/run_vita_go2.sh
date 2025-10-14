#!/bin/bash
# Direct launch script for vita_go2_control
export AMENT_PREFIX_PATH='/home/unitree/vlaa/ros2_ws/install/vita_go2_control:/home/unitree/vlaa/ros2_ws/install/unitree_go:/home/unitree/vlaa/3thrdparties/unitree_ros2/install/unitree_ros2_example:/home/unitree/vlaa/3thrdparties/unitree_ros2/install/unitree_hg:/home/unitree/vlaa/3thrdparties/unitree_ros2/install/unitree_go:/home/unitree/vlaa/3thrdparties/unitree_ros2/install/unitree_api:/opt/ros/humble'
export COLCON_PREFIX_PATH='/home/unitree/vlaa/ros2_ws/install:/home/unitree/vlaa/3thrdparties/unitree_ros2/install'
export CMAKE_PREFIX_PATH='/home/unitree/vlaa/ros2_ws/install:/home/unitree/vlaa/3thrdparties/unitree_ros2/install'
export LD_LIBRARY_PATH='/home/unitree/vlaa/ros2_ws/install/unitree_go/lib:/home/unitree/vlaa/3thrdparties/unitree_ros2/install/lib:/home/unitree/vlaa/3thrdparties/unitree_ros2/install/unitree_go/lib:/home/unitree/vlaa/3thrdparties/unitree_ros2/install/unitree_api/lib:/opt/ros/humble/lib'
export PYTHONPATH='/home/unitree/vlaa/ros2_ws/install/unitree_go/local/lib/python3.10/dist-packages:/home/unitree/vlaa/3thrdparties/unitree_ros2/install/unitree_go/local/lib/python3.10/dist-packages:/opt/ros/humble/local/lib/python3.10/dist-packages'
ros2 run vita_go2_control vita_go2_control --ros-args -p server:=10.1.101.37 -p port:=8081
