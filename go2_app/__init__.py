#!/usr/bin/env python3
"""
Go2 Application Package

This package contains modules for Go2 robot control and VITA server communication.
"""

from go2_app.logging import setup_logging, get_class_logger
from go2_app.constants import (
    INPUT_GAIN,
    received_data,
    stats
)
from go2_app.socketio_client import VITASocketIOClient
from go2_app.go2_ros import Go2ROS

__all__ = [
    'setup_logging',
    'get_class_logger',
    'INPUT_GAIN',
    'received_data',
    'stats',
    'VITASocketIOClient',
    'Go2ROS'
]
