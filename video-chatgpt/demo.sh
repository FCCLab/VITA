#!/bin/bash

cd /workspace/Video-ChatGPT

# Remove existing demo videos directory and recreate it
rm -rf /workspace/Video-ChatGPT/video_chatgpt/demo/demo_sample_videos
mkdir -p /workspace/Video-ChatGPT/video_chatgpt/demo/demo_sample_videos

# Copy videos from mounted directory to the demo directory (inside Gradio working directory)
if [ -d "/workspace/videos" ] && [ "$(ls -A /workspace/videos)" ]; then
    echo "Copying demo videos to Gradio working directory..."
    cp /workspace/videos/* /workspace/Video-ChatGPT/video_chatgpt/demo/demo_sample_videos/
    echo "Demo videos copied successfully"
else
    echo "Warning: No videos found in /workspace/videos/"
    echo "Demo will work but without example videos"
fi

# Add current directory to Python path so video_chatgpt module can be found
export PYTHONPATH="/workspace/Video-ChatGPT:$PYTHONPATH"

# Run the demo (without projection_path since we don't have the Video-ChatGPT projection weights)
python video_chatgpt/demo/video_demo.py \
    --model-name /workspace/downloads/LLaVA-7B-Lightening-v1-1 \
    --host 0.0.0.0 --port 7860
