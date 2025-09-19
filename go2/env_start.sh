#!/bin/bash

# Disable X11 forwarding, use webRTC instead
cp .container.cfg ../3thrdparties/IsaacLab/docker/.container.cfg

cd ../3thrdparties/IsaacLab/docker
python3 container.py start ros2
