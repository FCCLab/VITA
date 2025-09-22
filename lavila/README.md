# LaViLa Docker Setup

This Docker setup provides a complete environment for running [LaViLa (Learning Video Representations from Large Language Models)](https://github.com/facebookresearch/LaViLa) - a state-of-the-art approach for learning video representations from Large Language Models.

## 🚀 Quick Start

### Prerequisites
- Docker and Docker Compose installed
- NVIDIA GPU with CUDA support
- NVIDIA Container Toolkit installed

### 1. Start the LaViLa Container
```bash
cd lavila
docker compose up -d
```

### 2. Access Jupyter Notebook
Open your browser and navigate to:
```
http://localhost:8888
```

### 3. Run LaViLa Demo
Access the container and run the narrator demo:
```bash
docker exec -it lavila-container bash
cd /workspace/LaViLa
python demo_narrator.py --help
```

## 📁 Project Structure

```
lavila/
├── docker-compose.yaml          # Docker Compose configuration
├── Dockerfile                  # Container build instructions
├── README.md                   # This file
├── data/                       # Input videos directory
├── models/                     # Pre-trained models directory
├── outputs/                    # Results and outputs directory
└── notebooks/                  # Jupyter notebooks directory

../3thrdparties/LaViLa/         # LaViLa source code (git submodule)
├── lavila/                     # LaViLa package
├── demo_narrator.py           # Main demo script
├── eval_narrator.py           # Evaluation script
├── requirements.txt           # Python dependencies
└── README.md                  # LaViLa documentation
```

## 🔧 Configuration

### Environment Variables
- `PYTHONUNBUFFERED=1` - Unbuffered Python output
- `PYTHONDONTWRITEBYTECODE=1` - Disable .pyc file generation
- `CUDA_HOME=/usr/local/cuda` - CUDA installation path
- `NVIDIA_VISIBLE_DEVICES=all` - Make all GPUs visible
- `NVIDIA_DRIVER_CAPABILITIES=compute,utility` - GPU capabilities

### Volume Mounts
- `../3thrdparties/LaViLa:/workspace/LaViLa` - LaViLa source code
- `./data:/workspace/data` - Input videos
- `./models:/workspace/models` - Pre-trained models
- `./outputs:/workspace/outputs` - Results and outputs
- `./notebooks:/workspace/notebooks` - Jupyter notebooks

### Ports
- `8888:8888` - Jupyter notebook interface
- `8080:8080` - Web demo interface (optional)

## 🛠️ Usage

### Basic Usage

#### 1. Video Narration Demo
```bash
# Access the container
docker exec -it lavila-container bash

# Run the narrator demo
cd /workspace/LaViLa
python demo_narrator.py --video_path /workspace/data/your_video.mp4
```

#### 2. Jupyter Notebook
- Open `http://localhost:8888` in your browser
- Create a new notebook or open existing ones
- Use the LaViLa API in your notebooks

#### 3. Evaluation
```bash
# Run evaluation on datasets
python eval_narrator.py --dataset_path /workspace/data/dataset
```

### Advanced Usage

#### 1. Training
```bash
# Fine-tune on custom dataset
python main_finetune_classification.py --config configs/your_config.yaml
```

#### 2. Inference
```bash
# Run inference on videos
python main_infer_narrator.py --video_dir /workspace/data/videos --output_dir /workspace/outputs
```

## 📦 What's Included

### Pre-installed Software
- **Python 3.10** with pip
- **CUDA 12.1.1** with cuDNN 8 development tools
- **PyTorch 2.0.1** with CUDA 11.8 support
- **TorchVision 0.15.2** for computer vision
- **OpenCV** for video processing
- **FFmpeg** for video/audio processing
- **Jupyter Notebook** for interactive development

### LaViLa Dependencies
- **timm 0.5.4** - PyTorch image models
- **decord 0.6.0** - Video decoding
- **einops 0.4.1** - Tensor operations
- **pandas 1.4.2** - Data manipulation
- **pytorchvideo 0.1.5** - Video understanding
- **transformers 4.27** - Hugging Face transformers
- **spacy 3.4.1** - Natural language processing
- **scikit-learn 1.1.1** - Machine learning utilities

### Pre-trained Models
LaViLa models will be automatically downloaded on first use. The models include:
- **NARRATOR**: Visually conditioned LLM for video narration
- **Video-Language Encoders**: For video-text understanding
- **Classification Models**: For video classification tasks

## 🎯 Demo Examples

### 1. Video Narration
Based on the [Colab notebook](https://colab.research.google.com/drive/1l-jdwQLIg0NnbRGMC6ogNWwiLLHzXffL):

```python
import torch
from lavila.models import load_model

# Load the narrator model
model = load_model('narrator')

# Process a video
video_path = '/workspace/data/your_video.mp4'
narrations = model.narrate(video_path)

print("Generated narrations:")
for narration in narrations:
    print(f"- {narration}")
```

### 2. Video Classification
```python
from lavila.models import load_model

# Load classification model
model = load_model('classification')

# Classify video
video_path = '/workspace/data/your_video.mp4'
predictions = model.classify(video_path)

print(f"Predicted class: {predictions['class']}")
print(f"Confidence: {predictions['confidence']}")
```

## 🐛 Troubleshooting

### Common Issues

#### 1. CUDA Out of Memory
```
RuntimeError: CUDA out of memory
```
**Solution**: Reduce batch size or use a GPU with more memory.

#### 2. Model Download Issues
```
Error downloading model
```
**Solution**: Check internet connection and try again. Models are downloaded on first use.

#### 3. Video Format Issues
```
Unsupported video format
```
**Solution**: Convert video to MP4 format using FFmpeg:
```bash
ffmpeg -i input_video.avi -c:v libx264 -c:a aac output_video.mp4
```

#### 4. Port Already in Use
```
Port 8888 is already in use
```
**Solution**: Change the port in `docker-compose.yaml` or stop other services.

### Debugging Commands

#### Check Container Status
```bash
docker compose ps
```

#### View Container Logs
```bash
docker compose logs -f lavila
```

#### Check GPU Access
```bash
docker exec lavila-container nvidia-smi
```

#### Test PyTorch CUDA
```bash
docker exec lavila-container python -c "import torch; print(f'CUDA available: {torch.cuda.is_available()}')"
```

#### Check LaViLa Installation
```bash
docker exec lavila-container python -c "import lavila; print('LaViLa installed successfully')"
```

## 🔄 Development

### Rebuilding the Container
If you make changes to the Dockerfile:

```bash
docker compose down
docker compose up --build -d
```

### Adding Custom Models
1. Place model files in `./models/` directory
2. Restart the container: `docker compose restart`

### Custom Notebooks
1. Create notebooks in `./notebooks/` directory
2. Access them via Jupyter at `http://localhost:8888`

### Accessing the Container
```bash
docker exec -it lavila-container bash
```

## 📚 Additional Resources

- [LaViLa Paper](http://arxiv.org/abs/2212.04501) - Original research paper
- [LaViLa GitHub](https://github.com/facebookresearch/LaViLa) - Source code repository
- [Colab Demo](https://colab.research.google.com/drive/1l-jdwQLIg0NnbRGMC6ogNWwiLLHzXffL) - Interactive demo
- [Hugging Face Demo](https://huggingface.co/spaces/nateraw/lavila) - Web demo
- [LaViLa Website](http://facebookresearch.github.io/LaViLa) - Project website

## 🤝 Contributing

When making changes to the Docker setup:

1. Test your changes locally
2. Update this README if needed
3. Ensure all dependencies are properly installed
4. Verify the container builds and runs successfully

## 📄 License

This Docker setup is part of the LaViLa project. Please refer to the [LaViLa license](https://github.com/facebookresearch/LaViLa/blob/main/LICENSE) for usage terms.

## 🎉 Getting Started

1. **Clone and setup**: The LaViLa repository is already available as a git submodule
2. **Start container**: `docker compose up -d`
3. **Access Jupyter**: Open `http://localhost:8888`
4. **Try the demo**: Run `python demo_narrator.py --help` in the container
5. **Explore**: Check out the examples in the `notebooks/` directory

Happy video understanding with LaViLa! 🎬🤖
