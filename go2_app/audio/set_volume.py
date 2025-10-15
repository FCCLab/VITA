#!/usr/bin/env python3
"""
System Volume Control Script

This script allows you to control the system audio volume using PulseAudio.
"""

import subprocess
import sys
import argparse

def get_current_volume():
    """Get the current system volume."""
    try:
        result = subprocess.run(['pactl', 'get-sink-volume', '0'], 
                              capture_output=True, text=True, check=True)
        # Parse the volume percentage from output like "Volume: front-left: 65536 / 100% / 0.00 dB"
        lines = result.stdout.strip().split('\n')
        for line in lines:
            if 'Volume:' in line and '%' in line:
                # Extract percentage
                parts = line.split('%')
                if len(parts) >= 2:
                    volume_part = parts[0].split()[-1]
                    return int(volume_part)
        return None
    except subprocess.CalledProcessError:
        return None

def set_volume(volume_percent):
    """Set the system volume to the specified percentage."""
    try:
        subprocess.run(['pactl', 'set-sink-volume', '0', f'{volume_percent}%'], 
                      check=True)
        return True
    except subprocess.CalledProcessError:
        return False

def main():
    parser = argparse.ArgumentParser(description='Control system audio volume')
    parser.add_argument('volume', nargs='?', type=int, 
                       help='Volume percentage (0-100). If not provided, shows current volume.')
    parser.add_argument('--get', action='store_true', 
                       help='Get current volume')
    
    args = parser.parse_args()
    
    if args.get or args.volume is None:
        # Show current volume
        current_vol = get_current_volume()
        if current_vol is not None:
            print(f"Current system volume: {current_vol}%")
        else:
            print("Could not get current volume")
            sys.exit(1)
    else:
        # Set volume
        if not 0 <= args.volume <= 100:
            print("Volume must be between 0 and 100")
            sys.exit(1)
        
        if set_volume(args.volume):
            print(f"System volume set to {args.volume}%")
        else:
            print("Failed to set volume")
            sys.exit(1)

if __name__ == '__main__':
    main()
