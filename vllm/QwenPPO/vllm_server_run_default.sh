docker stop vllm-server

docker rm vllm-server

docker run --gpus all -d \
  -p 20100:8000 \
  --name vllm-server \
  vllm/vllm-openai:latest \
  --model Qwen/Qwen2.5-0.5B-Instruct \
  --trust-remote-code

docker logs -f vllm-server
