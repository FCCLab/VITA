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


def get_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description='VITA Server - Multimodal AI Assistant')
    parser.add_argument('--model_path', help='Path to VITA model', default='/workspace/vita/outputs/vita1.5')
    parser.add_argument('--host', help='Server host', default='127.0.0.1')
    parser.add_argument('--port', type=int, help='Server port', default=8081)
    parser.add_argument('--max_users', type=int, help='Maximum concurrent users', default=1)
    parser.add_argument('--timeout', type=int, help='User session timeout (seconds)', default=600)
    parser.add_argument('--debug', action='store_true', help='Enable debug mode')
    parser.add_argument('--log_dir', help='Directory for log files', default='./logs')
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
    
    # Create stop events for graceful shutdown
    listener_stop_event = manager.Event()
    model_stop_event = manager.Event()
    
    # Create processes
    processes = []
    
    # Start model manager process
    logger.info("🧠 Starting VITA Model Manager process...")
    model_proc = multiprocessing.Process(
        target=model_process,
        args=(args.model_path, listener_to_model_queue, model_to_listener_text_queue, model_to_listener_audio_queue, model_to_listener_tool_queue, model_stop_event, args.log_dir, args.debug),
        name="VITAModelManager"
    )
    model_proc.start()
    processes.append(model_proc)
    
    # Start server process
    logger.info("👂 Starting VITA Server process...")
    server_proc = multiprocessing.Process(
        target=server_process,
        args=(args, listener_to_model_queue, model_to_listener_text_queue, model_to_listener_audio_queue, model_to_listener_tool_queue, listener_stop_event, args.host, args.port, args.debug, args.log_dir),
        name="VITAServer"
    )
    server_proc.start()
    processes.append(server_proc)
    
    # Set up signal handlers for graceful shutdown
    def signal_handler(signum, frame):
        logger.info(f"\n🛑 Received signal {signum}, shutting down...")
        cleanup_processes(processes, [listener_stop_event, model_stop_event], logger)
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    logger.info(f"🌐 VITA Server started on {args.host}:{args.port}")
    logger.info("📊 Process status:")
    for proc in processes:
        logger.info(f"   {proc.name} (PID: {proc.pid}) - {'Running' if proc.is_alive() else 'Stopped'}")
    
    try:
        # Wait for processes
        while True:
            time.sleep(1)
            # Check if any process died
            for proc in processes:
                if not proc.is_alive():
                    logger.error(f"❌ Process {proc.name} died unexpectedly")
                    cleanup_processes(processes, [listener_stop_event, model_stop_event], logger)
                    sys.exit(1)
                    
    except KeyboardInterrupt:
        logger.info("\n🛑 Server stopped by user")
    except Exception as e:
        logger.error(f"❌ Server error: {e}")
    finally:
        cleanup_processes(processes, [listener_stop_event, model_stop_event], logger)

if __name__ == "__main__":
    main()
