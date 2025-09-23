docker stop vllm-server

docker rm vllm-server

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

docker run --gpus all -d \
  -p 20100:8000 \
  -v $SCRIPT_DIR/../../checkpoints/verl_examples/gsm8k/global_step_90/:/models \
  --name vllm-server \
  vllm/vllm-openai:latest \
  --model /models/actor/huggingface \
  --trust-remote-code

docker logs -f vllm-server
