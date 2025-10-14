#!/usr/bin/env python3
"""
ROS2 Environment Setup for Go2ROS

This script sets up the proper environment for importing unitree_go messages.
"""

import os
import sys
import subprocess
import glob
import ctypes

def setup_ros_environment():
    """Setup the ROS2 environment for unitree_go message imports."""
    # Source the ROS2 overlay to populate environment like typesupport libs
    setup_script = "/home/unitree/vlaa/3thrdparties/unitree_ros2/install/setup.sh"
    if os.path.exists(setup_script):
        try:
            # Capture the environment after sourcing the script
            command = f"bash -c 'source {setup_script} >/dev/null 2>&1 && env'"
            proc = subprocess.run(command, shell=True, capture_output=True, text=True, executable="/bin/bash")
            if proc.returncode == 0:
                for line in proc.stdout.splitlines():
                    if '=' in line:
                        key, value = line.split('=', 1)
                        # Merge into current process environment
                        os.environ[key] = value
                print(f"✅ Sourced {setup_script}")
            else:
                print(f"⚠️  Failed to source {setup_script}: {proc.stderr}")
        except Exception as e:
            print(f"⚠️  Error sourcing {setup_script}: {e}")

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
    
    # Ensure core ROS variables exist (in case sourcing failed)
    os.environ.setdefault('ROS_DOMAIN_ID', '0')
    os.environ.setdefault('AMENT_PREFIX_PATH', '/home/unitree/vlaa/3thrdparties/unitree_ros2/install')
    os.environ.setdefault('COLCON_PREFIX_PATH', '/home/unitree/vlaa/3thrdparties/unitree_ros2/install')
    os.environ.setdefault('CMAKE_PREFIX_PATH', '/home/unitree/vlaa/3thrdparties/unitree_ros2/install')
    # Ensure LD_LIBRARY_PATH includes installed libs
    ld_lib_additions = [
        '/home/unitree/vlaa/3thrdparties/unitree_ros2/install/lib',
        '/home/unitree/vlaa/3thrdparties/unitree_ros2/install/unitree_go/lib',
        '/home/unitree/vlaa/3thrdparties/unitree_ros2/install/unitree_api/lib',
        os.path.join(os.environ.get('ROS_DISTRO', 'foxy') and '/opt/ros/foxy/lib'),
    ]
    current_ld = os.environ.get('LD_LIBRARY_PATH', '')
    for p in ld_lib_additions:
        if p and os.path.isdir(p) and p not in current_ld:
            current_ld = f"{p}:{current_ld}" if current_ld else p
    os.environ['LD_LIBRARY_PATH'] = current_ld
    # Prefer FastRTPS as default RMW if not set
    os.environ.setdefault('RMW_IMPLEMENTATION', 'rmw_fastrtps_cpp')
    
    # Try to import the message
    try:
        from unitree_go.msg import WirelessController
        print("✅ Successfully imported unitree_go.msg.WirelessController")
        # Additionally, ensure typesupport shared libraries are loadable
        ts_candidates = [
            '/home/unitree/vlaa/3thrdparties/unitree_ros2/install/unitree_go/lib/libunitree_go__rosidl_typesupport_c.so',
            '/home/unitree/vlaa/3thrdparties/unitree_ros2/install/unitree_go/lib/libunitree_go__rosidl_typesupport_fastrtps_c.so',
        ]
        # Include any found under install paths
        ts_candidates.extend(glob.glob('/home/unitree/vlaa/3thrdparties/unitree_ros2/install/**/libunitree_go__rosidl_typesupport_*c.so', recursive=True))
        for libpath in ts_candidates:
            if os.path.exists(libpath):
                try:
                    ctypes.CDLL(libpath)
                    # Loaded successfully
                except Exception as e:
                    print(f"⚠️  Could not dlopen {libpath}: {e}")
        return True
    except ImportError as e:
        print(f"❌ Failed to import unitree_go.msg.WirelessController: {e}")
        return False

if __name__ == '__main__':
    setup_ros_environment()
