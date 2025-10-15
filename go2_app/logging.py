#!/usr/bin/env python3
"""
Logging utilities for Go2 applications.

This module provides logging setup and management functions.
"""

import os
import logging
from datetime import datetime

# Add FATAL level (higher than CRITICAL)
FATAL = logging.CRITICAL + 10
logging.addLevelName(FATAL, 'FATAL')

def fatal(self, message, *args, **kwargs):
    """Log a message with severity 'FATAL'."""
    if self.isEnabledFor(FATAL):
        self._log(FATAL, message, args, **kwargs)

# Add fatal method to Logger class
logging.Logger.fatal = fatal


def setup_logging(log_level=logging.INFO):
    """Setup logging to file in ./logs directory."""
    # Create logs directory if it doesn't exist
    os.makedirs('./logs', exist_ok=True)
    
    # Create timestamp for log filename
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    
    # Configure root logger with FATAL level support
    logging.basicConfig(
        level=min(log_level, FATAL),  # Ensure FATAL level is always available
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler()  # Console output
        ]
    )
    
    return timestamp


def get_class_logger(class_name):
    """Get a dedicated logger for a specific class."""
    # Create logs directory if it doesn't exist
    os.makedirs('./logs', exist_ok=True)
    
    # Create class-specific log file (single file per class)
    log_filename = f'./logs/{class_name}.log'
    
    # Create logger for this class
    logger = logging.getLogger(class_name)
    
    # Add file handler if not already added
    if not any(isinstance(h, logging.FileHandler) for h in logger.handlers):
        file_handler = logging.FileHandler(log_filename)
        file_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
        logger.addHandler(file_handler)
        logger.setLevel(min(logging.INFO, FATAL))  # Ensure FATAL level is available
        # Prevent duplicate logs to console
        logger.propagate = False
    
    return logger
