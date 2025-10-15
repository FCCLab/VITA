"""
Common logging utility for VITA components.
Provides centralized logging configuration with file and console output.
"""

import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Optional


class VITALogger:
    """
    Centralized logger for VITA components.
    
    Features:
    - Event-only logging (no progress logs)
    - File output to logs directory
    - Console output with colors
    - Automatic log rotation
    - Component-specific log files
    """
    
    _loggers = {}  # Cache of created loggers
    _log_dir = None
    
    @classmethod
    def get_logger(cls, component_name: str, log_level: int = logging.INFO) -> logging.Logger:
        """
        Get or create a logger for a component.
        
        Args:
            component_name: Name of the component (e.g., 'server', 'model', 'tts', 'tool')
            log_level: Logging level (default: INFO)
            
        Returns:
            Configured logger instance
        """
        # Return cached logger if exists
        if component_name in cls._loggers:
            return cls._loggers[component_name]
        
        # Create new logger
        logger = logging.getLogger(f"vita.{component_name}")
        logger.setLevel(log_level)
        logger.propagate = False  # Don't propagate to root logger
        
        # Clear any existing handlers
        logger.handlers = []
        
        # Setup log directory
        log_dir = cls._get_log_dir()
        
        # Create file handler
        log_filename = f"vita_{component_name}.log"
        log_filepath = os.path.join(log_dir, log_filename)
        
        try:
            file_handler = logging.FileHandler(log_filepath, mode='a', encoding='utf-8')
            file_handler.setLevel(log_level)
            
            # File format: timestamp - component - level - message
            file_formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            file_handler.setFormatter(file_formatter)
            logger.addHandler(file_handler)
            
        except (PermissionError, OSError) as e:
            # If file logging fails, continue with console only
            print(f"⚠️ Warning: Could not create log file {log_filepath}: {e}")
        
        # Create console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(log_level)
        
        # Console format: timestamp - level - component - message (with timestamps)
        console_formatter = logging.Formatter(
            '%(asctime)s - %(levelname)s - [%(name)s] %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        console_handler.setFormatter(console_formatter)
        logger.addHandler(console_handler)
        
        # Cache and return
        cls._loggers[component_name] = logger
        
        logger.info(f"📋 Logger initialized for {component_name} (log file: {log_filepath})")
        
        return logger
    
    @classmethod
    def _get_log_dir(cls) -> str:
        """
        Get or create the logs directory.
        
        Returns:
            Path to logs directory (with fallback options)
        """
        if cls._log_dir is not None:
            return cls._log_dir
        
        # Try multiple locations in order of preference
        log_dir_options = [
            './logs',         # Preferred: ./logs/ in current directory
            '/tmp/vita_logs', # Fallback 1: /tmp/vita_logs
            os.path.expanduser('~/vita_logs'),  # Fallback 2: ~/vita_logs
            '.',              # Fallback 3: current directory
        ]
        
        for log_dir in log_dir_options:
            try:
                os.makedirs(log_dir, exist_ok=True)
                
                # Test if we can write to this directory
                test_file = os.path.join(log_dir, '.vita_test')
                with open(test_file, 'w') as f:
                    f.write('test')
                os.remove(test_file)
                
                cls._log_dir = log_dir
                print(f"📂 Log directory: {os.path.abspath(log_dir)}")
                return log_dir
                
            except (PermissionError, OSError):
                continue
        
        # If all options fail, use current directory without logging
        cls._log_dir = '.'
        print(f"⚠️ Warning: Using current directory for logs")
        return cls._log_dir
    
    @classmethod
    def set_log_level(cls, component_name: str, log_level: int):
        """
        Change log level for a component.
        
        Args:
            component_name: Name of the component
            log_level: New logging level
        """
        if component_name in cls._loggers:
            logger = cls._loggers[component_name]
            logger.setLevel(log_level)
            for handler in logger.handlers:
                handler.setLevel(log_level)
            logger.info(f"🔧 Log level changed to {logging.getLevelName(log_level)}")
    
    @classmethod
    def cleanup_old_logs(cls, days: int = 7):
        """
        Clean up log files older than specified days.
        
        Args:
            days: Number of days to keep logs
        """
        if cls._log_dir is None:
            cls._get_log_dir()
        
        try:
            log_path = Path(cls._log_dir)
            cutoff_time = datetime.now().timestamp() - (days * 24 * 60 * 60)
            
            removed_count = 0
            for log_file in log_path.glob("vita_*.log"):
                if log_file.stat().st_mtime < cutoff_time:
                    log_file.unlink()
                    removed_count += 1
            
            if removed_count > 0:
                print(f"🧹 Cleaned up {removed_count} old log files")
                
        except Exception as e:
            print(f"⚠️ Warning: Could not clean up old logs: {e}")


# Convenience function for getting logger
def get_logger(component_name: str, log_level: int = logging.INFO) -> logging.Logger:
    """
    Get a logger for a component.
    
    Args:
        component_name: Name of the component (e.g., 'server', 'model', 'tts', 'tool')
        log_level: Logging level (default: INFO)
        
    Returns:
        Configured logger instance
        
    Example:
        >>> from logger import get_logger
        >>> logger = get_logger('server')
        >>> logger.info('🚀 Server starting...')
    """
    return VITALogger.get_logger(component_name, log_level)

