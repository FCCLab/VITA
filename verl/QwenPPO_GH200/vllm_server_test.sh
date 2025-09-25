#!/bin/bash

curl http://localhost:20100/v1/completions \
  -H "Content-Type: application/json" \
  -d '{
        "model": "/models/actor/huggingface",
        "prompt": "Hello from Docker!",
        "max_tokens": 50
      }'
