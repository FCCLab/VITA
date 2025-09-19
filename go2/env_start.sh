#!/bin/bash

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

[ -f .isaac-lab-docker-history ] || touch .isaac-lab-docker-history

echo "Stopping the container"
$SCRIPT_DIR/env_stop.sh

cd ${SCRIPT_DIR}/../3thrdparties/IsaacLab/docker
python3 container.py start ros2
python3 container.py stop ros2

echo "Starting the container"
cd ${SCRIPT_DIR}
docker compose \
--env-file ../3thrdparties/IsaacLab/docker/.env.base  \
--env-file ../3thrdparties/IsaacLab/docker/.env.ros2  \
up -d --build --remove-orphans
