#!/usr/bin/env python3
"""
Go2ROS Simple - Simplified ROS2 implementation for Go2 robot control

This module provides a simplified approach that can work without full ROS2 runtime
by using the command-line interface but with proper message handling.
"""

import subprocess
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
    print("✅ Successfully imported unitree_go.msg.WirelessController")
except ImportError as e:
    print(f"❌ Failed to import unitree_go.msg.WirelessController: {e}")
    raise ImportError(f"unitree_go.msg.WirelessController not available: {e}")


class Go2ROSSimple:
    """Simplified ROS2 interface for Go2 robot control using command-line with proper message handling."""
    
    def __init__(self, setup_sh_path="/home/unitree/vlaa/3thrdparties/unitree_ros2/install/setup.sh"):
        self.setup_sh_path = setup_sh_path
        self.topic = "/wirelesscontroller"
        self.msg_type = "unitree_go/msg/WirelessController"
        self.logger = self._get_logger()
        self.logger.info("🤖 Go2ROSSimple initialized")
    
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
    
    def _execute_command(self, command: str) -> Tuple[bool, str]:
        """Execute a shell command and return success status and output."""
        try:
            result = subprocess.run(
                command, 
                shell=True, 
                executable='/bin/bash',
                capture_output=True, 
                text=True, 
                timeout=10
            )
            if result.returncode == 0:
                self.logger.info(f"✅ Command executed successfully")
                return True, result.stdout
            else:
                self.logger.error(f"❌ Command failed: {result.stderr}")
                return False, result.stderr
        except subprocess.TimeoutExpired:
            self.logger.error("❌ Command timed out")
            return False, "Command timed out"
        except Exception as e:
            self.logger.error(f"❌ Command error: {e}")
            return False, str(e)
    
    def publish_control(self, lx: float = 0.0, ly: float = 0.0, rx: float = 0.0, 
                       ry: float = 0.0, keys: int = 0, rate: int = 20, times: int = 1) -> Tuple[bool, str]:
        """Publish wireless controller command to ROS2 topic using command-line with proper message handling."""
        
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
        
        # Check if this is a movement control (any stick values are non-zero)
        is_movement = lx != 0.0 or ly != 0.0 or rx != 0.0 or ry != 0.0
        
        if is_movement:
            # For movement controls: publish once, wait, then stop
            self.logger.info(f"🎮 Movement control detected: lx={lx}, ly={ly}, rx={rx}, ry={ry}")
            
            # Publish movement command once
            command = (
                f"source {self.setup_sh_path} && "
                f"ros2 topic pub {self.topic} {self.msg_type} "
                f"'{{lx: {lx}, ly: {ly}, rx: {rx}, ry: {ry}, keys: {keys}}}' "
                f"--once "
                f"--qos-reliability reliable --qos-durability volatile --qos-history keep_last --qos-depth 10"
            )
            
            # Execute movement command
            success, output = self._execute_command(command)
            if not success:
                return success, output
            
            # Calculate wait duration: times * (1/rate) seconds
            wait_duration = times / rate
            self.logger.info(f"⏳ Waiting {wait_duration:.2f} seconds before stopping...")
            time.sleep(wait_duration)
            
            # Send stop command (0,0,0,0)
            stop_command = (
                f"source {self.setup_sh_path} && "
                f"ros2 topic pub {self.topic} {self.msg_type} "
                f"'{{lx: 0.0, ly: 0.0, rx: 0.0, ry: 0.0, keys: 0}}' "
                f"--once "
                f"--qos-reliability reliable --qos-durability volatile --qos-history keep_last --qos-depth 10"
            )
            
            # Execute stop command
            stop_success, stop_output = self._execute_command(stop_command)
            if stop_success:
                self.logger.info("✅ Movement control completed successfully")
                return True, "Movement control completed successfully"
            else:
                self.logger.error(f"❌ Stop command failed: {stop_output}")
                return False, f"Movement executed but stop failed: {stop_output}"
        else:
            # For non-movement controls (keys only): publish at specified rate
            command = (
                f"source {self.setup_sh_path} && "
                f"ros2 topic pub {self.topic} {self.msg_type} "
                f"'{{lx: {lx}, ly: {ly}, rx: {rx}, ry: {ry}, keys: {keys}}}' "
                f"-r {rate} --times {times} "
                f"--qos-reliability reliable --qos-durability volatile --qos-history keep_last --qos-depth 10"
            )
            
            self.logger.info(f"🎮 Publishing non-movement control: keys={keys}, rate={rate}, times={times}")
            return self._execute_command(command)
    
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
            times = command.get('times', 1)

            # Special emergency stop: keys == -1000
            if keys == -1000:
                self.logger.info("🛑 Emergency stop requested (keys = -1000). Stopping all actions now.")
                # Force immediate stop: zero all axes and keys
                stop_success, stop_output = self.publish_control(lx=0.0, ly=0.0, rx=0.0, ry=0.0, keys=0, rate=10, times=1)
                if stop_success:
                    self.logger.info("✅ Emergency stop command sent successfully")
                    return True, "Emergency stop executed"
                else:
                    self.logger.error(f"❌ Emergency stop failed: {stop_output}")
                    return False, f"Emergency stop failed: {stop_output}"
            
            self.logger.info(f"🤖 Executing tool command: {tool_name}")
            self.logger.info(f"   Parameters: lx={lx}, ly={ly}, rx={rx}, ry={ry}, keys={keys}, rate={rate}, times={times}")
            
            # Execute the command
            success, output = self.publish_control(lx, ly, rx, ry, keys, rate, times)
            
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
        return self.publish_control(keys=1056, rate=10, times=5)
    
    def sit_down(self) -> Tuple[bool, str]:
        """Make the robot sit down."""
        self.logger.info("🤖 Sitting down")
        return self.publish_control(keys=513, rate=10, times=5)
    
    def stretch(self) -> Tuple[bool, str]:
        """Make the robot stretch."""
        self.logger.info("🤖 Stretching")
        return self.publish_control(keys=272, rate=10, times=5)
    
    def shake_hands(self) -> Tuple[bool, str]:
        """Make the robot shake hands."""
        self.logger.info("🤖 Shaking hands")
        return self.publish_control(keys=528, rate=10, times=5)
    
    def show_love(self) -> Tuple[bool, str]:
        """Make the robot show love."""
        self.logger.info("🤖 Showing love")
        return self.publish_control(keys=2064, rate=10, times=5)
    
    def pounce(self) -> Tuple[bool, str]:
        """Make the robot pounce."""
        self.logger.info("🤖 Pouncing")
        return self.publish_control(keys=1025, rate=10, times=5)
    
    def jump_forward(self) -> Tuple[bool, str]:
        """Make the robot jump forward."""
        self.logger.info("🤖 Jumping forward")
        return self.publish_control(keys=257, rate=10, times=5)
    
    def greet(self) -> Tuple[bool, str]:
        """Make the robot greet."""
        self.logger.info("🤖 Greeting")
        return self.publish_control(keys=258, rate=10, times=5)
    
    def dance(self) -> Tuple[bool, str]:
        """Make the robot dance."""
        self.logger.info("🤖 Dancing")
        return self.publish_control(keys=514, rate=10, times=5)
    
    def stop(self) -> Tuple[bool, str]:
        """Stop the robot."""
        self.logger.info("🤖 Stopping")
        return self.publish_control(keys=0, rate=10, times=3)
    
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
        success, message = go2_ros.publish_control(keys=0, rate=1, times=1)
        print(f"Test result: {success}, {message}")
        
        print("✅ Go2ROSSimple test completed")
        
    except Exception as e:
        print(f"❌ Error during testing: {e}")
        import traceback
        traceback.print_exc()
