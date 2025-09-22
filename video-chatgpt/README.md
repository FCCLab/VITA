# Video-ChatGPT Docker Setup

This directory contains Docker configuration for running [Video-ChatGPT](https://github.com/mbzuai-oryx/Video-ChatGPT) - a model for detailed video understanding via large vision and language models.

## 🚀 Quick Start

### Prerequisites

- Docker and Docker Compose installed
- NVIDIA Docker runtime configured
- CUDA-compatible GPU with at least 8GB VRAM
- At least 16GB system RAM

### 1. Download the Model

```bash
cd /home/vantuan_ngo/vlaa/video-chatgpt

# Download the LLaVA-7B-Lightening-v1-1 model
./download.sh
```

### 2. Add Your Videos (Optional)

```bash
# Create videos directory and add your own videos
mkdir -p ./videos
# Copy your video files to ./videos/ directory
```

### 3. Build and Start the Container

```bash
docker compose up --build -d
```

The demo will automatically start and be accessible via web interface.

### 4. Access the Demo

- **Web Interface**: http://localhost:7860 (or check logs for public URL)
- **Container Access**: `docker exec -it video-chatgpt-container bash`

## 📁 Directory Structure

```
video-chatgpt/
├── Dockerfile                 # Container definition
├── docker-compose.yaml       # Multi-service orchestration
├── demo.sh                   # Demo startup script
├── download.sh               # Model download script
├── README.md                 # This file
├── .gitignore               # Git ignore rules
├── downloads/               # Downloaded models (auto-created)
│   └── LLaVA-7B-Lightening-v1-1/
└── videos/                  # Your video files (create this)
```

## 🎯 Usage Examples

### 1. Web Interface Demo

The demo automatically starts when you run `docker compose up --build -d`. Access it at:
- **Local**: http://localhost:7860
- **Public URL**: Check container logs for the public Gradio URL

### 2. Using the Web Interface

1. **Upload a video**: Click "Upload Video" and select your video file
2. **Ask questions**: Type questions like:
   - "What is happening in this video?"
   - "Describe the actions in detail"
   - "What objects can you see?"
   - "What is the main subject doing?"

### 3. Demo Videos

The container includes sample videos for testing:
- Go2 Backward Jump.mp4
- Go2 Forward Jump.mp4
- sample_15.mp4
- sample_2.mp4
- sample_6.mp4
- sample_8.mp4

### 4. Container Access

```bash
# Access the container for debugging or manual testing
docker exec -it video-chatgpt-container bash

# Inside the container, you can run:
cd /workspace/Video-ChatGPT
python video_chatgpt/demo/video_demo.py --help
```

## 🔧 Configuration

### Environment Variables

- `NVIDIA_VISIBLE_DEVICES`: GPU device selection (default: all)
- `CUDA_VISIBLE_DEVICES`: CUDA device selection (default: 0)
- `GRADIO_SERVER_NAME`: Gradio server hostname (default: 0.0.0.0)
- `GRADIO_SERVER_PORT`: Gradio server port (default: 7860)

### Volume Mounts

- `../3thrdparties/Video-ChatGPT` → `/workspace/Video-ChatGPT` (source code)
- `./downloads` → `/workspace/downloads` (model weights)
- `./videos` → `/workspace/videos` (your video files)

## 📦 Model Setup

### Automatic Model Download

```bash
# Download LLaVA-7B-Lightening-v1-1 model
./download.sh

# Show help
./download.sh help
```

This script will:
- Create `downloads/` directory
- Download the LLaVA-7B-Lightening-v1-1 model from [Hugging Face](https://huggingface.co/mmaaz60/LLaVA-7B-Lightening-v1-1)
- Set up everything for use with the Docker container

### Manual Model Download

If you prefer to download manually:

```bash
# Create downloads directory
mkdir -p downloads

# Download using Python
python3 -c "
from huggingface_hub import snapshot_download
snapshot_download(
    repo_id='mmaaz60/LLaVA-7B-Lightening-v1-1',
    local_dir='./downloads/LLaVA-7B-Lightening-v1-1'
)
"
```

### Model Information

- **Model**: LLaVA-7B-Lightening-v1-1
- **Repository**: [mmaaz60/LLaVA-7B-Lightening-v1-1](https://huggingface.co/mmaaz60/LLaVA-7B-Lightening-v1-1)
- **Size**: ~13GB
- **License**: cc-by-4.0
- **Base Model**: LLaVA (Large Language and Vision Assistant)
- **Specialization**: Video understanding and conversation

## 🎬 Video Requirements

### Supported Video Formats
- **Formats**: MP4, AVI, MOV, MKV, WebM
- **Maximum resolution**: 1920x1080 (recommended)
- **Duration**: 10-60 seconds (optimal for processing)
- **File size**: < 100MB (recommended)
- **Frame rate**: 1-30 FPS

### Adding Your Videos

1. **Create videos directory**:
   ```bash
   mkdir -p ./videos
   ```

2. **Copy your videos**:
   ```bash
   cp /path/to/your/video.mp4 ./videos/
   ```

3. **Restart container** (if already running):
   ```bash
   docker compose restart
   ```

Your videos will be available in the web interface for upload and analysis.

## 🚨 Troubleshooting

### Common Issues

1. **Model Not Found Error**
   ```bash
   # Make sure you've downloaded the model first
   ./download.sh
   
   # Check if model exists
   ls -la ./downloads/LLaVA-7B-Lightening-v1-1/
   ```

2. **CUDA Out of Memory**
   ```bash
   # Check GPU memory usage
   nvidia-smi
   
   # Restart container to free memory
   docker compose restart
   ```

3. **Web Interface Not Accessible**
   ```bash
   # Check if container is running
   docker ps
   
   # Check container logs
   docker logs video-chatgpt-container
   
   # Look for the public URL in logs
   docker logs video-chatgpt-container | grep "public URL"
   ```

4. **Gradio File Access Error**
   ```bash
   # This is fixed in the current setup
   # Videos are now copied instead of symlinked
   # If you see this error, restart the container
   docker compose restart
   ```

5. **Demo Videos Not Showing**
   ```bash
   # Check if videos directory exists and has content
   ls -la ./videos/
   
   # Restart container to refresh demo videos
   docker compose restart
   ```

### Logs and Debugging

```bash
# View container logs
docker logs video-chatgpt-container

# View real-time logs
docker logs -f video-chatgpt-container

# Access container for debugging
docker exec -it video-chatgpt-container bash

# Check demo script execution
docker exec video-chatgpt-container bash -c "ls -la /workspace/Video-ChatGPT/video_chatgpt/demo/demo_sample_videos/"
```

## 🔄 Development Workflow

### 1. Code Changes

The source code is mounted as a volume, so changes are reflected immediately:

```bash
# Edit code on host
vim ../3thrdparties/Video-ChatGPT/video_chatgpt/demo/video_demo.py

# Restart container to apply changes
docker compose restart
```

### 2. Install New Dependencies

```bash
# Add to requirements.txt
echo "new-package==1.0.0" >> ../3thrdparties/Video-ChatGPT/requirements.txt

# Rebuild container
docker compose up --build -d
```

### 3. Debug Mode

```bash
# Start with debug logging (no -d flag)
docker compose up --build

# Or access container for debugging
docker exec -it video-chatgpt-container bash
```

### 4. Custom Demo Script

You can modify `demo.sh` to customize the demo startup:

```bash
# Edit the demo script
vim demo.sh

# Restart container to apply changes
docker compose restart
```

## 📊 Performance Tips

1. **GPU Memory Optimization**
   - Ensure you have at least 8GB VRAM
   - Close other GPU-intensive applications
   - Use `nvidia-smi` to monitor GPU usage

2. **Video Processing**
   - Use MP4 format for best compatibility
   - Keep videos under 100MB for faster processing
   - Limit video duration to 10-60 seconds for optimal results

3. **Model Performance**
   - LLaVA-7B-Lightening-v1-1: Good balance of performance and speed
   - First inference may be slower due to model loading
   - Subsequent inferences on the same video are faster

## ✅ Current Status

- ✅ **Docker Setup**: Fully functional
- ✅ **Model Download**: Automated via `download.sh`
- ✅ **Web Interface**: Gradio demo working
- ✅ **Demo Videos**: 6 sample videos included
- ✅ **GPU Support**: CUDA 12.1.1 with PyTorch 2.1.0
- ✅ **File Access**: Fixed Gradio file access issues

## 🔗 Useful Links

- [Video-ChatGPT Paper](https://arxiv.org/abs/2306.05424)
- [Original Repository](https://github.com/mbzuai-oryx/Video-ChatGPT)
- [Hugging Face Models](https://huggingface.co/Video-ChatGPT)
- [Demo Website](https://www.ival-mbzuai.com/video-chatgpt)
- [LLaVA-7B-Lightening-v1-1 Model](https://huggingface.co/mmaaz60/LLaVA-7B-Lightening-v1-1)

## 📝 License

This Docker setup follows the same license as the original Video-ChatGPT project. Please refer to the [original repository](https://github.com/mbzuai-oryx/Video-ChatGPT) for licensing information.

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test with Docker Compose
5. Submit a pull request

## 📞 Support

For issues related to:
- **Docker setup**: Create an issue in this repository
- **Video-ChatGPT model**: Check the [original repository](https://github.com/mbzuai-oryx/Video-ChatGPT)
- **CUDA/GPU issues**: Check NVIDIA Docker documentation
- **Model download issues**: Check your internet connection and disk space

## 🎉 Quick Test

To verify everything is working:

```bash
# 1. Download model
./download.sh

# 2. Start container
docker compose up --build -d

# 3. Check logs for public URL
docker logs video-chatgpt-container | grep "public URL"

# 4. Access the demo and try uploading a video!
```
