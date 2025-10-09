"""
Tool system for VITA server.
Handles tool calls detected in text streams.
"""

import logging
import os
from typing import Dict, Any
from abc import ABC, abstractmethod


def _setup_tool_logger():
    """Setup logger for tool system."""
    # Setup logger
    logger = logging.getLogger("vita_tool")
    logger.setLevel(logging.INFO)
    
    # Remove existing handlers to avoid duplicates
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
    
    try:
        # Try different log file locations
        log_locations = [
            "./logs/vita_tool.log",  # Current directory
            "/tmp/vita_tool.log",  # Temp directory
            os.path.expanduser("~/vita_tool.log")  # Home directory
        ]
        
        file_handler = None
        for log_file in log_locations:
            try:
                file_handler = logging.FileHandler(log_file)
                logger.info(f"Using log file: {log_file}")
                break
            except (PermissionError, OSError):
                continue
        
        if file_handler is None:
            raise PermissionError("Could not create log file in any location")
        file_handler.setLevel(logging.INFO)
        
        # Create formatter
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        file_handler.setFormatter(formatter)
        
        # Add handler to logger
        logger.addHandler(file_handler)
        
    except (PermissionError, OSError) as e:
        # Fallback to console logging if file logging fails
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
        logger.warning(f"Could not create log file, using console logging: {e}")
    
    return logger


# Global tool logger
TOOL_LOGGER = _setup_tool_logger()


class Tool(ABC):
    """Abstract base class for tools."""
    
    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description
        self.logger = TOOL_LOGGER
    
    @abstractmethod
    def execute(self, server: str, **kwargs) -> Any:
        """Execute the tool with given server and parameters."""
        pass


class CalculatorTool(Tool):
    """Simple calculator tool for mathematical operations."""
    
    def __init__(self):
        super().__init__(
            name="calculator",
            description="Perform basic mathematical calculations"
        )
    
    def execute(self, server: str, **kwargs) -> Any:
        """Execute calculator operation."""
        self.logger.info(f"Calculator tool executing on server: {server}")
        self.logger.info(f"Calculator arguments: {kwargs}")
        
        try:
            expression = kwargs.get("expression", "")
            if not expression:
                self.logger.warning("Calculator: No expression provided")
                return {"error": "No expression provided"}
            
            # Simple evaluation (in production, use a safer math parser)
            result = eval(expression)
            
            self.logger.info(f"Calculator: {expression} = {result}")
            return {
                "status": "success",
                "server": server,
                "result": result,
                "expression": expression
            }
        except Exception as e:
            self.logger.error(f"Calculator error: {e}")
            return {"error": str(e)}


class WeatherTool(Tool):
    """Mock weather tool for demonstration."""
    
    def __init__(self):
        super().__init__(
            name="weather",
            description="Get weather information for a location"
        )
    
    def execute(self, server: str, **kwargs) -> Any:
        """Execute weather query."""
        self.logger.info(f"Weather tool executing on server: {server}")
        self.logger.info(f"Weather arguments: {kwargs}")
        
        try:
            location = kwargs.get("location", "")
            if not location:
                self.logger.warning("Weather: No location provided")
                return {"error": "No location provided"}
            
            # Mock weather data
            weather_data = {
                "status": "success",
                "server": server,
                "location": location,
                "temperature": "22°C",
                "condition": "Sunny",
                "humidity": "65%",
                "wind": "5 km/h"
            }
            
            self.logger.info(f"Weather query for {location}: {weather_data}")
            return weather_data
        except Exception as e:
            self.logger.error(f"Weather tool error: {e}")
            return {"error": str(e)}


class WirelessControllerTool(Tool):
    """Wireless controller tool for robot control."""
    
    def __init__(self):
        super().__init__(
            name="wirelesscontroller",
            description="Control robot movement using wireless controller"
        )
    
    def execute(self, server: str, **kwargs) -> Any:
        """Execute wireless controller command."""
        self.logger.info(f"WirelessController tool executing on server: {server}")
        self.logger.info(f"WirelessController arguments: {kwargs}")
        
        try:
            # Extract arguments
            lx = kwargs.get("lx", 0.0)  # left stick x axis (-1.0 to 1.0)
            ly = kwargs.get("ly", 0.0)  # left stick y axis (-1.0 to 1.0)
            rx = kwargs.get("rx", 0.0)  # right stick x axis (-1.0 to 1.0)
            ry = kwargs.get("ry", 0.0)  # right stick y axis (-1.0 to 1.0)
            keys = kwargs.get("keys", 0)  # button state
            rate = kwargs.get("rate", 10)  # publish rate (Hz)
            times = kwargs.get("times", 1)  # number of times to repeat
            
            self.logger.info(f"WirelessController: lx={lx}, ly={ly}, rx={rx}, ry={ry}, keys={keys}, rate={rate}, times={times}")
            
            # Validate input ranges
            for axis, value in [("lx", lx), ("ly", ly), ("rx", rx), ("ry", ry)]:
                if not -1.0 <= value <= 1.0:
                    self.logger.error(f"WirelessController: Invalid {axis} value: {value}")
                    return {"error": f"{axis} must be between -1.0 and 1.0, got {value}"}
            
            # Mock controller command execution
            command_result = {
                "status": "success",
                "server": server,
                "command": {
                    "lx": lx,
                    "ly": ly,
                    "rx": rx,
                    "ry": ry,
                    "keys": keys,
                    "rate": rate,
                    "times": times
                },
                "message": f"Robot control command executed on {server}: move({lx:.2f}, {ly:.2f}), rotate({rx:.2f}, {ry:.2f}), keys={keys}, rate={rate}Hz, repeat={times} times"
            }
            
            self.logger.info(f"WirelessController command executed successfully: {command_result}")
            return command_result
            
        except Exception as e:
            self.logger.error(f"WirelessController error: {e}")
            return {"error": str(e)}


# Tool registry
TOOLS = {
    "wirelesscontroller": WirelessControllerTool(),
    "calculator": CalculatorTool(),
    "weather": WeatherTool()
}


def get_tool_by_name(tool_name: str) -> Tool:
    """Get tool by name from registry."""
    TOOL_LOGGER.info(f"Requesting tool: {tool_name}")
    
    if tool_name not in TOOLS:
        TOOL_LOGGER.error(f"Tool '{tool_name}' not found. Available tools: {list(TOOLS.keys())}")
        raise ValueError(f"Tool '{tool_name}' not found. Available tools: {list(TOOLS.keys())}")
    
    TOOL_LOGGER.info(f"Tool '{tool_name}' found and returned")
    return TOOLS[tool_name]
