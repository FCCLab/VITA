#!/bin/bash

curl http://localhost:20100/v1/completions \
  -H "Content-Type: application/json" \
  -d '{
        "model": "Qwen/Qwen2.5-VL-3B-Instruct",
        "prompt": "Hello from Docker!",
        "max_tokens": 50
      }'
