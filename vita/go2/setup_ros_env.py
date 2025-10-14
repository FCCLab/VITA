#!/usr/bin/env python3
"""
ROS2 Environment Setup for Go2ROS

This script sets up the proper environment for importing unitree_go messages.
"""

import os
import sys

def setup_ros_environment():
    """Setup the ROS2 environment for unitree_go message imports."""
    
    # Add the unitree_go Python package to the path
    unitree_go_path = "/home/unitree/vlaa/3thrdparties/unitree_ros2/install/unitree_go/local/lib/python3.10/dist-packages"
    
    if unitree_go_path not in sys.path:
        sys.path.insert(0, unitree_go_path)
        print(f"✅ Added {unitree_go_path} to Python path")
    
    # Add other necessary paths
    additional_paths = [
        "/home/unitree/vlaa/3thrdparties/unitree_ros2/install/unitree_go/lib/python3.10/site-packages",
        "/home/unitree/vlaa/3thrdparties/unitree_ros2/install/unitree_api/local/lib/python3.10/dist-packages",
    ]
    
    for path in additional_paths:
        if os.path.exists(path) and path not in sys.path:
            sys.path.insert(0, path)
            print(f"✅ Added {path} to Python path")
    
    # Set environment variables for ROS2
    os.environ['ROS_DOMAIN_ID'] = '0'
    os.environ['AMENT_PREFIX_PATH'] = '/home/unitree/vlaa/3thrdparties/unitree_ros2/install'
    os.environ['COLCON_PREFIX_PATH'] = '/home/unitree/vlaa/3thrdparties/unitree_ros2/install'
    os.environ['CMAKE_PREFIX_PATH'] = '/home/unitree/vlaa/3thrdparties/unitree_ros2/install'
    
    # Set library path
    os.environ['LD_LIBRARY_PATH'] = '/home/unitree/vlaa/3thrdparties/unitree_ros2/install/unitree_go/lib:' + os.environ.get('LD_LIBRARY_PATH', '')
    
    # Use FastRTPS as RMW implementation
    os.environ['RMW_IMPLEMENTATION'] = 'rmw_fastrtps_cpp'
    
    # Try to import the message
    try:
        from unitree_go.msg import WirelessController
        print("✅ Successfully imported unitree_go.msg.WirelessController")
        return True
    except ImportError as e:
        print(f"❌ Failed to import unitree_go.msg.WirelessController: {e}")
        return False

if __name__ == '__main__':
    setup_ros_environment()
