#!/usr/bin/env python3
"""
Go2ROS Simple - ROS2 implementation for Go2 robot control using rclpy only

This module publishes `unitree_go/msg/WirelessController` messages via rclpy.
All command-line `ros2` fallback logic has been removed.
"""

import time
import threading
from typing import Optional, Tuple

# Setup ROS environment and import message type
try:
    # Import the setup script to configure the environment
    from setup_ros_env import setup_ros_environment
    if not setup_ros_environment():
        raise ImportError("Failed to setup ROS environment")
    
    # Now import the message type
    from unitree_go.msg import WirelessController
    # Try ROS2 Python client
    try:
        import rclpy
        from rclpy.node import Node
        _RCLPY_AVAILABLE = True
    except Exception:
        _RCLPY_AVAILABLE = False
    print("✅ Successfully imported unitree_go.msg.WirelessController")
except ImportError as e:
    print(f"❌ Failed to import unitree_go.msg.WirelessController: {e}")
    raise ImportError(f"unitree_go.msg.WirelessController not available: {e}")


class Go2ROSSimple:
    """ROS2 interface for Go2 robot control using rclpy publisher only."""
    
    def __init__(self, setup_sh_path="/home/unitree/vlaa/3thrdparties/unitree_ros2/install/setup.sh"):
        # setup_sh_path retained for backward compatibility but no longer used
        self.topic = "/wirelesscontroller"
        self.logger = self._get_logger()
        self.logger.info("🤖 Go2ROSSimple initialized")

        # rclpy publishing members
        self._rclpy_ready = False
        self._rclpy_ctx = None
        self._rclpy_node: Optional[Node] = None
        self._rclpy_pub = None
        self._rclpy_lock = threading.Lock()

        if _RCLPY_AVAILABLE:
            try:
                # Initialize rclpy in a separate context to avoid interfering with any external apps
                self._rclpy_ctx = rclpy.Context()
                rclpy.init(context=self._rclpy_ctx)
                self._rclpy_node = rclpy.create_node('go2_control_client', context=self._rclpy_ctx)
                self._rclpy_pub = self._rclpy_node.create_publisher(WirelessController, self.topic, 10)
                self._rclpy_ready = True
                self.logger.info("✅ rclpy publisher initialized")
            except Exception as e:
                self.logger.error(f"❌ rclpy initialization failed: {e}")
                self._rclpy_ready = False
    
    def _ensure_rclpy_publisher(self) -> bool:
        """Ensure rclpy node and publisher are available; try lazy init if not."""
        if self._rCLPY_available():
            return True
        # Try lazy import and init
        try:
            # Ensure ROS environment is prepared before initializing rclpy
            try:
                from setup_ros_env import setup_ros_environment
                setup_ros_environment()
            except Exception as e:
                self.logger.warning(f"⚠️ ROS environment setup encountered an issue: {e}")

            # Import rclpy lazily if not already available
            try:
                # If previously unavailable, attempt import now
                from rclpy import init as _init  # noqa: F401
                import rclpy as _rclpy  # noqa: F401
            except Exception as e:
                self.logger.error(f"❌ rclpy not available: {e}")
                return False

            # Initialize context and node if missing
            if self._rclpy_ctx is None:
                self._rclpy_ctx = rclpy.Context()
                rclpy.init(context=self._rclpy_ctx)
            if self._rclpy_node is None:
                self._rclpy_node = rclpy.create_node('go2_control_client', context=self._rclpy_ctx)
            if self._rclpy_pub is None:
                self._rclpy_pub = self._rclpy_node.create_publisher(WirelessController, self.topic, 10)
            self._rclpy_ready = True
            self.logger.info("✅ rclpy publisher initialized (lazy)")
            return True
        except Exception as e:
            self.logger.error(f"❌ Failed to initialize rclpy publisher: {e}")
            self._rclpy_ready = False
            return False

    def _get_logger(self):
        """Get a simple logger."""
        import logging
        logger = logging.getLogger('Go2ROSSimple')
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
            handler.setFormatter(formatter)
            logger.addHandler(handler)
            logger.setLevel(logging.INFO)
        return logger
    
    def publish_control(self, lx: float = 0.0, ly: float = 0.0, rx: float = 0.0, 
                       ry: float = 0.0, keys: int = 0, rate: int = 20, duration: float = 1.0) -> Tuple[bool, str]:
        """Publish wireless controller command to ROS2 topic using rclpy publisher."""
        
        # Create a proper WirelessController message to validate parameters
        try:
            msg = WirelessController()
            msg.lx = float(lx)
            msg.ly = float(ly)
            msg.rx = float(rx)
            msg.ry = float(ry)
            msg.keys = int(keys)
            
            self.logger.info(f"🎮 Publishing control: lx={msg.lx}, ly={msg.ly}, rx={msg.rx}, ry={msg.ry}, keys={msg.keys}")
        except Exception as e:
            self.logger.error(f"❌ Invalid message parameters: {e}")
            return False, f"Invalid message parameters: {e}"
        
        # Ensure rclpy publisher is available (lazy init if needed)
        if not self._ensure_rclpy_publisher():
            self.logger.error("❌ rclpy publisher not available; ensure ROS2 (rclpy) and `unitree_go` msgs are installed and sourced")
            return False, "rclpy publisher not available"

        try:
            is_movement = lx != 0.0 or ly != 0.0 or rx != 0.0 or ry != 0.0
            if is_movement:
                # Publish once, wait, then send stop
                self._publish_once(lx, ly, rx, ry, keys)
                wait_duration = max(0.0, float(duration))
                self.logger.info(f"⏳ Waiting {wait_duration:.2f} seconds before stopping...")
                time.sleep(wait_duration)
                self._publish_once(0.0, 0.0, 0.0, 0.0, 0)
                self.logger.info("✅ Movement control completed successfully")
                return True, "Movement control completed successfully"
            else:
                # Keys-only: publish at rate for duration
                self.logger.info(f"🎮 Publishing non-movement control via rclpy: keys={keys}, rate={rate}, duration={duration}")
                count = 0
                period = 1.0 / rate if rate > 0 else 0
                total_time = 0.0
                while total_time < duration:
                    self._publish_once(lx, ly, rx, ry, keys)
                    count += 1
                    if period > 0:
                        time.sleep(period)
                        total_time += period
                return True, "Keys command published"
        except Exception as e:
            self.logger.error(f"❌ rclpy publish failed: {e}")
            return False, f"rclpy publish failed: {e}"

    def _rCLPY_available(self) -> bool:
        return bool(self._rclpy_ready and self._rclpy_node and self._rclpy_pub)

    def _publish_once(self, lx: float, ly: float, rx: float, ry: float, keys: int) -> None:
        with self._rclpy_lock:
            msg = WirelessController()
            msg.lx = float(lx)
            msg.ly = float(ly)
            msg.rx = float(rx)
            msg.ry = float(ry)
            msg.keys = int(keys)
            self._rclpy_pub.publish(msg)
    
    def execute_tool_command(self, tool_result: dict) -> Tuple[bool, str]:
        """Execute a tool command from VITA server response."""
        try:
            # Extract command parameters - handle both old and new formats
            tool_name = tool_result.get('tool_name', tool_result.get('name', ''))
            command = tool_result.get('command', tool_result.get('arguments', {}))
            
            if tool_name != 'wirelesscontroller':
                self.logger.warning(f"⚠️ Unknown tool: '{tool_name}'")
                return False, f"Unknown tool: '{tool_name}'"
            
            # Extract wireless controller parameters
            lx = command.get('lx', 0.0)
            ly = command.get('ly', 0.0)
            rx = command.get('rx', 0.0)
            ry = command.get('ry', 0.0)
            keys = command.get('keys', 0)
            rate = command.get('rate', 20)
            duration = command.get('duration', 1.0)

            # Special emergency stop: keys == -1000
            if keys == -1000:
                self.logger.info("🛑 Emergency stop requested (keys = -1000). Stopping all actions now.")
                # Force immediate stop: zero all axes and keys
                stop_success, stop_output = self.publish_control(lx=0.0, ly=0.0, rx=0.0, ry=0.0, keys=0, rate=10, duration=1.0)
                if stop_success:
                    self.logger.info("✅ Emergency stop command sent successfully")
                    return True, "Emergency stop executed"
                else:
                    self.logger.error(f"❌ Emergency stop failed: {stop_output}")
                    return False, f"Emergency stop failed: {stop_output}"
            
            self.logger.info(f"🤖 Executing tool command: {tool_name}")
            self.logger.info(f"   Parameters: lx={lx}, ly={ly}, rx={rx}, ry={ry}, keys={keys}, rate={rate}, duration={duration}")
            
            # Execute the command
            success, output = self.publish_control(lx, ly, rx, ry, keys, rate, duration)
            
            if success:
                self.logger.info("✅ Tool command executed successfully")
                return True, "Command executed successfully"
            else:
                self.logger.error(f"❌ Tool command failed: {output}")
                return False, f"Command failed: {output}"
                
        except Exception as e:
            self.logger.error(f"❌ Error executing tool command: {e}")
            return False, f"Error: {e}"
    
    # Convenience methods for common robot actions
    def stand_up(self) -> Tuple[bool, str]:
        """Make the robot stand up from a fall."""
        self.logger.info("🤖 Standing up from fall")
        return self.publish_control(keys=1056, rate=10, duration=0.5)
    
    def sit_down(self) -> Tuple[bool, str]:
        """Make the robot sit down."""
        self.logger.info("🤖 Sitting down")
        return self.publish_control(keys=513, rate=10, duration=0.5)
    
    def stretch(self) -> Tuple[bool, str]:
        """Make the robot stretch."""
        self.logger.info("🤖 Stretching")
        return self.publish_control(keys=272, rate=10, duration=0.5)
    
    def shake_hands(self) -> Tuple[bool, str]:
        """Make the robot shake hands."""
        self.logger.info("🤖 Shaking hands")
        return self.publish_control(keys=528, rate=10, duration=0.5)
    
    def show_love(self) -> Tuple[bool, str]:
        """Make the robot show love."""
        self.logger.info("🤖 Showing love")
        return self.publish_control(keys=2064, rate=10, duration=0.5)
    
    def pounce(self) -> Tuple[bool, str]:
        """Make the robot pounce."""
        self.logger.info("🤖 Pouncing")
        return self.publish_control(keys=1025, rate=10, duration=0.5)
    
    def jump_forward(self) -> Tuple[bool, str]:
        """Make the robot jump forward."""
        self.logger.info("🤖 Jumping forward")
        return self.publish_control(keys=257, rate=10, duration=0.5)
    
    def greet(self) -> Tuple[bool, str]:
        """Make the robot greet."""
        self.logger.info("🤖 Greeting")
        return self.publish_control(keys=258, rate=10, duration=0.5)
    
    def dance(self) -> Tuple[bool, str]:
        """Make the robot dance."""
        self.logger.info("🤖 Dancing")
        return self.publish_control(keys=514, rate=10, duration=0.5)
    
    def stop(self) -> Tuple[bool, str]:
        """Stop the robot."""
        self.logger.info("🤖 Stopping")
        return self.publish_control(keys=0, rate=10, duration=0.3)
    
    def cleanup(self):
        """Clean up resources when the Go2ROS instance is no longer needed."""
        self.logger.info("🧹 Go2ROSSimple cleanup completed")


# Global instance for easy access
_go2_ros_simple_instance: Optional[Go2ROSSimple] = None


def get_go2_ros_simple() -> Go2ROSSimple:
    """Get the global Go2ROSSimple instance."""
    global _go2_ros_simple_instance
    if _go2_ros_simple_instance is None:
        _go2_ros_simple_instance = Go2ROSSimple()
    return _go2_ros_simple_instance


if __name__ == '__main__':
    # Test the simplified implementation
    print("🧪 Testing Go2ROSSimple...")
    
    try:
        go2_ros = get_go2_ros_simple()
        print("✅ Go2ROSSimple initialized successfully")
        
        # Test basic functionality
        print("🧪 Testing basic control...")
        success, message = go2_ros.publish_control(keys=0, rate=1, duration=1.0)
        print(f"Test result: {success}, {message}")
        
        print("✅ Go2ROSSimple test completed")
        
    except Exception as e:
        print(f"❌ Error during testing: {e}")
        import traceback
        traceback.print_exc()
