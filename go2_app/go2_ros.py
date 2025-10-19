#!/usr/bin/env python3
"""
Go2 robot control via ROS2.

This module contains the Go2ROS class for controlling the Go2 robot
through ROS2 communication.
"""

import time

from go2_app.logging import get_class_logger

# Conditional import for ROS2 components
try:
    from unitree_go.msg import WirelessController
    ROS2_AVAILABLE = True
except ImportError:
    ROS2_AVAILABLE = False
    # Create a dummy class for when ROS2 is not available
    class WirelessController:
        def __init__(self):
            self.lx = 0.0
            self.ly = 0.0
            self.rx = 0.0
            self.ry = 0.0
            self.keys = 0


class Go2ROS:
    """Go2 robot control via ROS2."""
    
    def __init__(self):
        self.logger = get_class_logger('Go2ROS')
        self.is_initialized = False
        
        # Try to initialize ROS2 components
        self._initialize_ros2()
    
    def _initialize_ros2(self):
        """Initialize ROS2 components."""
        if not ROS2_AVAILABLE:
            self.logger.warning("⚠️ ROS2 components not available - unitree_go module not found")
            self.is_initialized = False
            return
            
        try:
            # Import ROS2 components
            import rclpy
            
            # Initialize ROS2 if not already done
            if not rclpy.ok():
                rclpy.init()
            
            # Create node
            self.node = rclpy.create_node('vita_go2_client')
            
            # Create publishers
            self.wireless_controller_pub = self.node.create_publisher(
                WirelessController,
                '/wirelesscontroller',
                10
            )
            
            self.logger.info("✅ ROS2 components initialized successfully")
            self.is_initialized = True
            
        except ImportError as e:
            self.logger.warning(f"⚠️ ROS2 components not available: {e}")
            self.is_initialized = False
        except Exception as e:
            self.logger.error(f"❌ Failed to initialize ROS2: {e}")
            self.is_initialized = False
    
    def send_robot_command(self, command):
        """Send a command to the Go2 robot."""
        if not self.is_initialized:
            self.logger.warning("⚠️ ROS2 not initialized - cannot send robot command")
            return False
        
        try:

            # Create message
            msg = WirelessController()

            lx = command.get('lx', 0.0)
            ly = command.get('ly', 0.0)
            rx = command.get('rx', 0.0)
            ry = command.get('ry', 0.0)
            keys = command.get('keys', 0)
            duration = command.get('duration', 1.0)
            rate = command.get('rate', 10)

            if keys == -1000:
                msg.lx = 0.0
                msg.ly = 0.0
                msg.rx = 0.0
                msg.ry = 0.0
                msg.keys = 0
            else:
                msg.lx = lx
                msg.ly = ly
                msg.rx = rx
                msg.ry = ry
                msg.keys = keys

            if msg.keys != 0:
                standup_msg =  WirelessController()
                standup_msg.lx = 0.0
                standup_msg.ly = 0.0
                standup_msg.rx = 0.0
                standup_msg.ry = 0.0
                standup_msg.keys = 1056
                self.wireless_controller_pub.publish(standup_msg)
                time.sleep(1)

            self.wireless_controller_pub.publish(msg)
            self.logger.info(f"🤖 Sent robot msg: {msg}")

            if lx != 0.0 or ly != 0.0 or rx != 0.0 or ry != 0.0:
                start_time = time.time()
                self.logger.info(f"🤖 Sending robot msg for {duration} seconds at {rate} Hz")
                while time.time() - start_time < float(duration):
                    self.wireless_controller_pub.publish(msg)
                    time.sleep(max(0.0, float(duration)) / float(rate))
                
                # After movement duration, send zeroed message to stop motion
                msg.lx = 0.0
                msg.ly = 0.0
                msg.rx = 0.0
                msg.ry = 0.0
                msg.keys = 0
                self.wireless_controller_pub.publish(msg)
                self.logger.info(f"🤖 Sent robot msg: {msg}")

            return True
            
        except Exception as e:
            self.logger.error(f"❌ Error sending robot command: {e}")
            return False
    
    def cleanup(self):
        """Clean up ROS2 resources."""
        if self.is_initialized:
            try:
                self.node.destroy_node()
                rclpy.shutdown()
                self.logger.info("🧹 ROS2 resources cleaned up")
            except Exception as e:
                self.logger.error(f"❌ Error cleaning up ROS2 resources: {e}")
