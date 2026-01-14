#!/bin/bash

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"

# Change to the script directory (vita directory)
cd "$SCRIPT_DIR"

# Start JupyterLab with the working directory set
jupyter lab --allow-root --ip 0.0.0.0 --notebook-dir="$SCRIPT_DIR"
