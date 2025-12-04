#!/usr/bin/env python3
"""
VITA Server - Main Application Entry Point
Starts two processes: VITAServer (Flask/SocketIO) and VITAModelManager.
Manages queues and graceful shutdown.
"""

import os
import sys
import argparse
import multiprocessing
import signal
import time
import logging
from datetime import datetime

# Ensure the VITA repo is on PYTHONPATH
sys.path.insert(0, "/workspace/3thrdparties/VITA")
# Add the parent directory to the path to import our modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server import server_process
from model import model_process
from logger import get_logger


def get_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description='VITA Server - Multimodal AI Assistant')
    parser.add_argument('--model_path', help='Path to VITA model', default='/workspace/vita/outputs/vita1.5')
    parser.add_argument('--host', help='Server host', default='0.0.0.0')
    parser.add_argument('--port', type=int, help='Server port', default=8081)
    parser.add_argument('--max_users', type=int, help='Maximum concurrent users', default=1)
    parser.add_argument('--timeout', type=int, help='User session timeout (seconds)', default=600)
    parser.add_argument('--debug', action='store_true', help='Enable debug mode')
    parser.add_argument('--log_dir', help='Directory for log files', default='./logs')
    parser.add_argument('--no_restart', action='store_true', help='Disable auto-restart functionality')
    return parser.parse_args()


def setup_logging(log_dir: str, debug: bool = False) -> logging.Logger:
    """Set up logging for main process."""
    os.makedirs(log_dir, exist_ok=True)
    
    logger = logging.getLogger('vita_main')
    logger.setLevel(logging.DEBUG if debug else logging.INFO)
    
    # Remove existing handlers
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
    
    # File handler
    log_file = os.path.join(log_dir, 'vita_main.log')
    file_handler = logging.FileHandler(log_file)
    file_handler.setLevel(logging.DEBUG if debug else logging.INFO)
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    
    # Formatter
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)
    
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    return logger


class ProcessMonitor:
    """Monitors and manages process lifecycle with auto-restart capability."""
    
    def __init__(self, logger):
        self.logger = get_logger(self.__class__.__name__)
        self.processes = {}
        self.stop_events = {}
        self.restart_counts = {}
        self.max_restarts = -1  # -1 means unlimited restarts
        self.restart_delay = 0  # No delay between restart attempts
        self.should_restart = True
        
    def add_process(self, name, process, stop_event, restartable=True):
        """Add a process to monitor."""
        self.processes[name] = {
            'process': process,
            'stop_event': stop_event,
            'restartable': restartable,
            'original_args': None  # Will be set by the caller
        }
        self.stop_events[name] = stop_event
        self.restart_counts[name] = 0
        self.logger.info(f"📋 Added process '{name}' to monitor (PID: {process.pid})")
        
    def set_process_args(self, name, args):
        """Set the arguments needed to restart a process."""
        if name in self.processes:
            self.processes[name]['original_args'] = args
            
    def check_processes(self):
        """Check if any processes have died and restart them if needed."""
        dead_processes = []
        
        for name, proc_info in self.processes.items():
            process = proc_info['process']
            if not process.is_alive():
                dead_processes.append(name)
                
        for name in dead_processes:
            self._handle_dead_process(name)
            
        return len(dead_processes) == 0  # Return True if all processes are alive
        
    def _handle_dead_process(self, name):
        """Handle a dead process - restart if possible."""
        proc_info = self.processes[name]
        process = proc_info['process']
        restartable = proc_info['restartable']
        original_args = proc_info['original_args']
        
        self.logger.error(f"❌ Process '{name}' died unexpectedly (PID: {process.pid})")
        
        if not restartable:
            self.logger.error(f"❌ Process '{name}' is not restartable - shutting down all processes")
            self.should_restart = False
            return
            
        if original_args is None:
            self.logger.error(f"❌ No restart arguments available for '{name}' - shutting down all processes")
            self.should_restart = False
            return
            
        restart_count = self.restart_counts[name]
        if self.max_restarts > 0 and restart_count >= self.max_restarts:
            self.logger.error(f"❌ Process '{name}' exceeded maximum restart attempts ({self.max_restarts}) - shutting down all processes")
            self.should_restart = False
            return
            
        # Increment restart count
        self.restart_counts[name] += 1
        restart_count = self.restart_counts[name]
        
        if self.max_restarts > 0:
            self.logger.warning(f"🔄 Restarting process '{name}' (attempt {restart_count}/{self.max_restarts})")
        else:
            self.logger.warning(f"🔄 Restarting process '{name}' (attempt {restart_count}/unlimited)")
        
        # No delay - restart immediately
        
        # Create new process with original arguments
        new_process = multiprocessing.Process(
            target=original_args['target'],
            args=original_args['args'],
            name=original_args.get('name', name)
        )
        
        # Start the new process
        new_process.start()
        
        # Update the process info
        self.processes[name]['process'] = new_process
        
        self.logger.info(f"✅ Process '{name}' restarted successfully (new PID: {new_process.pid})")
        
    def stop_all_processes(self):
        """Stop all monitored processes."""
        self.should_restart = False
        self.logger.info("🧹 Stopping all monitored processes...")
        
        # Signal all processes to stop
        for stop_event in self.stop_events.values():
            stop_event.set()
        
        # Wait for processes to finish gracefully
        for name, proc_info in self.processes.items():
            process = proc_info['process']
            if process.is_alive():
                self.logger.info(f"⏳ Waiting for process '{name}' to stop...")
                process.join(timeout=5)
                if process.is_alive():
                    self.logger.warning(f"⚠️ Force terminating process '{name}' (PID: {process.pid})")
                    process.terminate()
                    process.join(timeout=2)
                    if process.is_alive():
                        process.kill()
                        self.logger.warning(f"🔪 Force killed process '{name}' (PID: {process.pid})")
        
        self.logger.info("✅ All processes stopped")
        
    def get_status(self):
        """Get status of all monitored processes."""
        status = {}
        for name, proc_info in self.processes.items():
            process = proc_info['process']
            status[name] = {
                'pid': process.pid,
                'alive': process.is_alive(),
                'restart_count': self.restart_counts[name],
                'restartable': proc_info['restartable']
            }
        return status


def cleanup_processes(processes, stop_events, logger):
    """Clean up all processes and resources."""
    logger.info("🧹 Cleaning up processes...")
    
    # Signal all processes to stop
    for stop_event in stop_events:
        stop_event.set()
    
    # Wait for processes to finish gracefully
    for process in processes:
        if process.is_alive():
            process.join(timeout=5)
            if process.is_alive():
                logger.warning(f"⚠️ Force terminating process {process.pid}")
                process.terminate()
                process.join(timeout=2)
                if process.is_alive():
                    process.kill()
    
    logger.info("✅ All processes cleaned up")


def main():
    """Main application entry point."""
    args = get_args()
    logger = setup_logging(args.log_dir, args.debug)
    logger.info("-" * 20)
    logger.info("🚀 Starting VITA Server...")
    
    # Update args.model_path to be the latest checkpoint in args.model_path
    def find_latest_checkpoint(model_dir):
        if not os.path.isdir(model_dir):
            return model_dir  # If not a directory, return as is
        # Look for subdirectories or files that look like checkpoints
        candidates = []
        for entry in os.listdir(model_dir):
            full_path = os.path.join(model_dir, entry)
            if os.path.isdir(full_path) and (entry.startswith("checkpoint") or entry.startswith("ckpt")):
                candidates.append((full_path, os.path.getmtime(full_path)))
            elif entry.endswith(".ckpt") or entry.endswith(".pt") or entry.endswith(".bin"):
                candidates.append((full_path, os.path.getmtime(full_path)))
        if not candidates:
            return model_dir  # No checkpoints found, return as is
        # Sort by modification time, descending
        candidates.sort(key=lambda x: x[1], reverse=True)
        return candidates[0][0]

    # Update model_path to latest checkpoint if possible
    logger.info(f"📋 Configuration:")
    latest_ckpt = find_latest_checkpoint(args.model_path)
    if latest_ckpt != args.model_path:
        logger.info(f"🔍 Found latest checkpoint: {latest_ckpt}")
        args.model_path = latest_ckpt
    logger.info(f"   Model Path: {args.model_path}")
    logger.info(f"   Host: {args.host}")
    logger.info(f"   Port: {args.port}")
    logger.info(f"   Max Users: {args.max_users}")
    logger.info(f"   Timeout: {args.timeout}s")
    logger.info(f"   Debug: {args.debug}")
    logger.info(f"   Log Dir: {args.log_dir}")
    logger.info(f"   Auto-restart: {'Disabled' if args.no_restart else 'Unlimited (no delay)'}")
    
    # Validate model path
    if not os.path.exists(args.model_path):
        logger.error(f"❌ Error: Model path '{args.model_path}' does not exist!")
        sys.exit(1)
    
    # Set up multiprocessing
    multiprocessing.set_start_method('spawn', force=True)
    
    # Create manager for shared objects
    manager = multiprocessing.Manager()
    
    # Create queues for communication between processes
    # listener -> model (requests)
    listener_to_model_queue = manager.Queue()
    # model -> listener (text responses)  
    model_to_listener_text_queue = manager.Queue()
    # model -> listener (audio responses)
    model_to_listener_audio_queue = manager.Queue()
    # model -> listener (tool results)
    model_to_listener_tool_queue = manager.Queue()
    # model TTS text input queue (externalized so server can clear it on VAD)
    model_tts_text_input_queue = manager.Queue()
    
    # Create stop events for graceful shutdown
    listener_stop_event = manager.Event()
    model_stop_event = manager.Event()
    
    # Create process monitor with unlimited restarts and no delay
    monitor = ProcessMonitor(logger)
    
    if args.no_restart:
        monitor.max_restarts = 0
        logger.info("🚫 Auto-restart disabled by user")
    
    # Start model manager process
    logger.info("🧠 Starting VITA Model Manager process...")
    model_proc = multiprocessing.Process(
        target=model_process,
        args=(args.model_path, listener_to_model_queue, model_to_listener_text_queue, model_to_listener_audio_queue, model_to_listener_tool_queue, model_tts_text_input_queue, model_stop_event, args.log_dir, args.debug),
        name="VITAModelManager"
    )
    model_proc.start()
    
    # Add model process to monitor with restart capability
    monitor.add_process("VITAModelManager", model_proc, model_stop_event, restartable=True)
    monitor.set_process_args("VITAModelManager", {
        'target': model_process,
        'args': (args.model_path, listener_to_model_queue, model_to_listener_text_queue, model_to_listener_audio_queue, model_to_listener_tool_queue, model_tts_text_input_queue, model_stop_event, args.log_dir, args.debug),
        'name': "VITAModelManager"
    })
    
    # Start server process
    logger.info("👂 Starting VITA Server process...")
    server_proc = multiprocessing.Process(
        target=server_process,
        args=(args, listener_to_model_queue, model_to_listener_text_queue, model_to_listener_audio_queue, model_to_listener_tool_queue, model_tts_text_input_queue, listener_stop_event, args.host, args.port, args.debug, args.log_dir),
        name="VITAServer"
    )
    server_proc.start()
    
    # Add server process to monitor with restart capability
    monitor.add_process("VITAServer", server_proc, listener_stop_event, restartable=True)
    monitor.set_process_args("VITAServer", {
        'target': server_process,
        'args': (args, listener_to_model_queue, model_to_listener_text_queue, model_to_listener_audio_queue, model_to_listener_tool_queue, model_tts_text_input_queue, listener_stop_event, args.host, args.port, args.debug, args.log_dir),
        'name': "VITAServer"
    })
    
    # Set up signal handlers for graceful shutdown
    def signal_handler(signum, frame):
        logger.info(f"\n🛑 Received signal {signum}, shutting down...")
        monitor.stop_all_processes()
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    logger.info(f"🌐 VITA Server started on {args.host}:{args.port}")
    logger.info("📊 Process status:")
    status = monitor.get_status()
    for name, info in status.items():
        logger.info(f"   {name} (PID: {info['pid']}) - {'Running' if info['alive'] else 'Stopped'} - Restarts: {info['restart_count']}")
    
    if monitor.max_restarts == 0:
        logger.info("🚫 Auto-restart disabled")
    else:
        logger.info("🔄 Auto-restart enabled - processes will be restarted immediately if they die unexpectedly")
        logger.info("📋 Unlimited restarts with no delay")
    
    try:
        # Main monitoring loop
        while monitor.should_restart:
            time.sleep(1)
            
            # Check if any processes have died
            all_alive = monitor.check_processes()
            
            if not all_alive and not monitor.should_restart:
                logger.error("❌ Critical process failure - shutting down")
                break
                
            # Log status every 60 seconds
            if int(time.time()) % 60 == 0:
                status = monitor.get_status()
                logger.info("📊 Process status update:")
                for name, info in status.items():
                    logger.info(f"   {name} (PID: {info['pid']}) - {'Running' if info['alive'] else 'Stopped'} - Restarts: {info['restart_count']}")
                    
    except KeyboardInterrupt:
        logger.info("\n🛑 Server stopped by user")
    except Exception as e:
        logger.error(f"❌ Server error: {e}")
    finally:
        monitor.stop_all_processes()

if __name__ == "__main__":
    main()
