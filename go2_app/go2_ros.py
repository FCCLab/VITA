#!/usr/bin/env python3
"""
Go2 robot control via ROS2.

This module contains the Go2ROS class for controlling the Go2 robot
through ROS2 communication.
"""

from go2_app.logging import get_class_logger


class Go2ROS:
    """Go2 robot control via ROS2."""
    
    def __init__(self):
        self.logger = get_class_logger('Go2ROS')
        self.is_initialized = False
        
        # Try to initialize ROS2 components
        self._initialize_ros2()
    
    def _initialize_ros2(self):
        """Initialize ROS2 components."""
        try:
            # Import ROS2 components
            import rclpy
            from unitree_go.msg import WirelessController
            
            # Initialize ROS2 if not already done
            if not rclpy.ok():
                rclpy.init()
            
            # Create node
            self.node = rclpy.create_node('vita_go2_client')
            
            # Create publishers
            self.wireless_controller_pub = self.node.create_publisher(
                WirelessController,
                '/wireless_controller',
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
    
    def send_robot_command(self, command_type, **kwargs):
        """Send a command to the Go2 robot."""
        if not self.is_initialized:
            self.logger.warning("⚠️ ROS2 not initialized - cannot send robot command")
            return False
        
        try:
            from unitree_go.msg import WirelessController
            
            # Create message
            msg = WirelessController()
            
            # Set command type and parameters
            if command_type == 'move':
                msg.lx = kwargs.get('lx', 0.0)
                msg.ly = kwargs.get('ly', 0.0)
                msg.rx = kwargs.get('rx', 0.0)
                msg.ry = kwargs.get('ry', 0.0)
            elif command_type == 'stop':
                msg.lx = 0.0
                msg.ly = 0.0
                msg.rx = 0.0
                msg.ry = 0.0
            
            # Publish message
            self.wireless_controller_pub.publish(msg)
            self.logger.info(f"🤖 Sent robot command: {command_type} with params: {kwargs}")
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
