# LaViLa Docker Container
# Learning Video Representations from Large Language Models
# Based on: https://colab.research.google.com/drive/1l-jdwQLIg0NnbRGMC6ogNWwiLLHzXffL

FROM nvidia/cuda:12.1.1-cudnn8-devel-ubuntu22.04

# Set environment variables
ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV CUDA_HOME=/usr/local/cuda
ENV PATH=${CUDA_HOME}/bin:${PATH}
ENV LD_LIBRARY_PATH=${CUDA_HOME}/lib64:${LD_LIBRARY_PATH}

# Set working directory
WORKDIR /workspace

# Install system dependencies including CUDA development tools
RUN apt-get update && apt-get install -y \
    python3.10 \
    python3.10-dev \
    python3-pip \
    git \
    wget \
    curl \
    vim \
    htop \
    ffmpeg \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libglib2.0-0 \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libgtk-3-0 \
    libavcodec-dev \
    libavformat-dev \
    libswscale-dev \
    libv4l-dev \
    libxvidcore-dev \
    libx264-dev \
    libjpeg-dev \
    libpng-dev \
    libtiff-dev \
    libatlas-base-dev \
    gfortran \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# CUDA development tools are already included in the base image

# Create symbolic link for python
RUN ln -s /usr/bin/python3.10 /usr/bin/python

# Upgrade pip
RUN python -m pip install --upgrade pip

# Install PyTorch with CUDA support (compatible with requirements.txt)
RUN pip install torch torchvision torchaudio -f https://download.pytorch.org/whl/torch_stable.html

# Install core dependencies (pinned versions for compatibility)
RUN pip install \
    timm==0.5.4 \
    decord==0.6.0 \
    einops==0.4.1 \
    pandas==1.4.2 \
    pytorchvideo==0.1.5 \
    transformers==4.27.0 \
    ftfy==4.4.3 \
    spacy==3.4.1 \
    scikit-learn==1.1.1

# Install additional dependencies for video processing
RUN pip install \
    opencv-python \
    pillow \
    "numpy<2.0" \
    matplotlib \
    seaborn \
    tqdm \
    jupyter \
    ipywidgets

# Install nlg-eval from git (skip if it fails due to compatibility issues)
RUN pip install git+https://github.com/Maluuba/nlg-eval.git@master || echo "nlg-eval installation failed, continuing without it"

# Fix NumPy compatibility issues by reinstalling packages that depend on it
RUN pip install --force-reinstall --no-deps \
    scikit-learn==1.1.1 \
    pandas==1.4.2 \
    matplotlib \
    seaborn

# Set working directory to LaViLa
WORKDIR /workspace/LaViLa
