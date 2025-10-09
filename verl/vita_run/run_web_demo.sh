#!/bin/bash

cd /workspace/3thrdparties/VITA/

python -m web_demo.server --model_path /workspace/3thrdparties/VITA/demo_VITA_ckpt --ip 0.0.0.0 --port 80123
