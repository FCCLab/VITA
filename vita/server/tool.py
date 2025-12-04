"""
Tool system for VITA server.
Handles tool calls detected in text streams.
"""

import os
from typing import Dict, Any
from abc import ABC, abstractmethod

from logger import get_logger


# Global tool logger
TOOL_LOGGER = get_logger('tool')


class Tool(ABC):
    """Abstract base class for tools."""
    
    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description
        self.logger = get_logger(self.__class__.__name__)
    
    @abstractmethod
    def execute(self, server: str, session_id: str, tool_queue, **kwargs) -> Any:
        """Execute the tool with given server, session_id, tool_queue and parameters.
        
        Args:
            server: Target server name
            session_id: Current session ID
            tool_queue: Queue to send tool commands/results
            **kwargs: Additional tool-specific arguments
        """
        pass


class CalculatorTool(Tool):
    """Simple calculator tool for mathematical operations."""
    
    def __init__(self):
        super().__init__(
            name="calculator",
            description="Perform basic mathematical calculations"
        )
    
    def execute(self, server: str, session_id: str, tool_queue, **kwargs) -> Any:
        """Execute calculator operation."""
        self.logger.info(f"Calculator tool executing on server: {server}, session: {session_id}")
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
    
    def execute(self, server: str, session_id: str, tool_queue, **kwargs) -> Any:
        """Execute weather query."""
        self.logger.info(f"Weather tool executing on server: {server}, session: {session_id}")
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
    """Wireless controller tool for robot control via Socket.IO."""
    
    def __init__(self):
        super().__init__(
            name="wirelesscontroller",
            description="Control robot movement using wireless controller"
        )
    
    def execute(self, server: str, session_id: str, tool_queue, **kwargs) -> Any:
        """Execute wireless controller command and send to queue."""
        self.logger.info(f"WirelessController tool executing on server: {server}, session: {session_id}")
        self.logger.info(f"WirelessController arguments: {kwargs}")
        
        try:
            # Extract arguments
            lx = kwargs.get("lx", 0.0)  # left stick x axis (-1.0 to 1.0)
            ly = kwargs.get("ly", 0.0)  # left stick y axis (-1.0 to 1.0)
            rx = kwargs.get("rx", 0.0)  # right stick x axis (-1.0 to 1.0)
            ry = kwargs.get("ry", 0.0)  # right stick y axis (-1.0 to 1.0)
            keys = kwargs.get("keys", 0)  # button state
            rate = kwargs.get("rate", 10)  # publish rate (Hz)
            duration = kwargs.get("duration", 1.0)  # duration in seconds
            
            self.logger.info(f"WirelessController: lx={lx}, ly={ly}, rx={rx}, ry={ry}, keys={keys}, rate={rate}, duration={duration}")
            
            # Validate input ranges
            for axis, value in [("lx", lx), ("ly", ly), ("rx", rx), ("ry", ry)]:
                if not -1.0 <= value <= 1.0:
                    self.logger.error(f"WirelessController: Invalid {axis} value: {value}")
                    return {"error": f"{axis} must be between -1.0 and 1.0, got {value}"}
            
            # Create command data
            command_data = {
                "type": "robot_command",
                "session_id": session_id,
                "server": server,
                "tool_name": "wirelesscontroller",
                "command": {
                    "lx": lx,
                    "ly": ly,
                    "rx": rx,
                    "ry": ry,
                    "keys": keys,
                    "rate": rate,
                    "duration": duration
                },
                "message": f"Robot control command: move({lx:.2f}, {ly:.2f}), rotate({rx:.2f}, {ry:.2f}), keys={keys}, rate={rate}Hz, duration={duration}s"
            }
            
            # Send command to the tool queue
            tool_queue.put(command_data)
            self.logger.info(f"✅ WirelessController command sent to queue for session {session_id}")
            
            return command_data
            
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
