"""
Audio Player Module - Dedicated audio functionality for VITA Go2

This module provides audio playback and recording capabilities for the Go2 voice control application.
"""

# Import constants from the main constants module
from go2_app.constants import (
    # Audio constants
    SAMPLE_RATE,
    CHUNK_SIZE,
    CHUNK_DURATION,
    
    # Device configuration
    INPUT_DEVICE_INDEX,
    OUTPUT_DEVICE_INDEX,
    OUTPUT_DEVICE_NAME,
    BLINK500B2_DEVICE_NAME,
    
    # Recording settings
    RECORDING_SAVE_ENABLED,
    RECORDING_SAVE_INTERVAL,
)

from go2_app.audio.audio_player import (
    # Audio processing functions
    resample_audio,
    
    # Device detection functions
    list_audio_devices,
    list_available_devices,
    list_available_speakers,
    find_blink500b2_device,
    test_blink500b2_device,
    find_default_input_device,
    test_default_input_device,
    find_blink500b2_by_pulseaudio_name,
    
    # Classes
    RingBuffer,
    AudioPlayer,
    
    # Logging
    get_class_logger,
)

from go2_app.audio.audio_recorder import (
    # Classes
    AudioRecorder,
)

__all__ = [
        # Audio constants
        'SAMPLE_RATE',
        'CHUNK_SIZE',
        'CHUNK_DURATION',
    
    # Device configuration
    'INPUT_DEVICE_INDEX',
    'OUTPUT_DEVICE_INDEX',
    'OUTPUT_DEVICE_NAME',
    'BLINK500B2_DEVICE_NAME',
    
    # Recording settings
    'RECORDING_SAVE_ENABLED',
    'RECORDING_SAVE_INTERVAL',
    
    # Audio processing functions
    'resample_audio',
    
    # Device detection functions
    'list_audio_devices',
    'list_available_devices',
    'list_available_speakers',
    'find_blink500b2_device',
    'test_blink500b2_device',
    'find_default_input_device',
    'test_default_input_device',
    'find_blink500b2_by_pulseaudio_name',
    
    # Classes
    'RingBuffer',
    'AudioPlayer',
    'AudioRecorder',
    
    # Logging
    'get_class_logger',
]
