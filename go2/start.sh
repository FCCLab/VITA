#!/bin/bash


# Choose WebRTC mode:
# LIVESTREAM=1 -> WebRTC over public networks
# LIVESTREAM=2 -> WebRTC over local/private networks
export LIVESTREAM=2

# If remote over the Internet, set your server's public IP:
export PUBLIC_IP=0.0.0.0

# If your task uses cameras or you want a rendered viewport, keep this on:
export ENABLE_CAMERAS=1

# Run any Lab script; example:
./isaaclab.sh -p scripts/demos/quadrupeds.py --headless

# ./isaaclab.sh -p scripts/tutorials/00_sim/log_time.py --headless
