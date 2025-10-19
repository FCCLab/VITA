#!/usr/bin/env python3
"""
Constants and global data structures for Go2 applications.

This module contains constants, global data structures, and configuration values.
"""

import time

# ============================================================================
# Audio Constants
# ============================================================================

# Audio constants
SAMPLE_RATE = 16000
CHUNK_DURATION = 0.5  # seconds
CHUNK_SIZE = int(SAMPLE_RATE * CHUNK_DURATION)

# Device selection
INPUT_DEVICE_INDEX = None  # None = use default device, 'blink500b2' = use Blink500B2+
BLINK500B2_DEVICE_NAME = "alsa_input.usb-Shenzhen_jiayz_photo_industrial_ltd_Blink500B2__XSP123456781001585002101FFFFFFfg-01.iec958-stereo"

# Audio output device selection
OUTPUT_DEVICE_INDEX = None  # Use ALSA device name instead of device index
OUTPUT_DEVICE_NAME = "pulse"  # Pulse device (routes to USB audio through PulseAudio)

# Recording settings
RECORDING_SAVE_ENABLED = False
RECORDING_SAVE_INTERVAL = 20  # seconds

# Additional constants not moved to audio_player
INPUT_GAIN = 0.2  # Input gain multiplier (0.5 = 50% of original level)

# Audio volume control
OUTPUT_VOLUME = 1.0  # Output volume multiplier (1.0 = 100% volume, 0.5 = 50% volume)

# ============================================================================
# Global Data Structures
# ============================================================================

# Global data structures for storing received data
received_data = {
    'text_chunks': [],
    'complete_text': '',
    'audio_chunks': [],
    'complete_audio': [],
    'tool_results': []
}

# Statistics tracking
stats = {
    'audio_dl': 0,  # audio download (received)
    'audio_ul': 0,  # audio upload (sent)
    'text_dl': 0,   # text download (received)
    'text_ul': 0,   # text upload (sent)
    'robot_commands_received': 0,
    'tool_results_received': 0,
    'last_stats_time': time.time()
}
