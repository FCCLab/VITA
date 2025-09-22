#!/bin/bash

# Video-ChatGPT Model Download Script for Host System
# This script downloads the LLaVA-7B-Lightening-v1-1 model to the host system
# and sets up the downloads directory for Docker volume mounting.

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

echo "Video-ChatGPT Model Download Script for Host System"
echo "=================================================="

# Configuration
DOWNLOAD_DIR="./downloads"
MODEL_NAME="LLaVA-7B-Lightening-v1-1"
HF_REPO_ID="mmaaz60/LLaVA-7B-Lightening-v1-1"
MODEL_DIR="$DOWNLOAD_DIR/$MODEL_NAME"


# Function to show help
show_help() {
    echo "Video-ChatGPT Download Script"
    echo ""
    echo "Usage: $0 [COMMAND]"
    echo ""
    echo "Commands:"
    echo "  (no command)    Download the LLaVA-7B-Lightening-v1-1 model"
    echo "  help            Show this help message"
    echo ""
    echo "Examples:"
    echo "  $0                                    # Download the model"
    echo "  $0 help                               # Show this help"
    echo ""
    echo "Features:"
    echo "  - Downloads LLaVA model from Hugging Face"
    echo "  - Sets up downloads directory for Docker volume mounting"
}

# Check command line arguments
case "${1:-}" in
    "help"|"-h"|"--help")
        show_help
        exit 0
        ;;
    "")
        # No command provided, continue with model download
        ;;
    *)
        print_error "Unknown command: $1"
        echo ""
        show_help
        exit 1
        ;;
esac

# Create downloads directory
print_status "Creating downloads directory..."
mkdir -p "$DOWNLOAD_DIR"

# Check if Python and huggingface_hub are available
if ! command -v python3 &> /dev/null; then
    print_error "Python3 is not installed!"
    exit 1
fi

# Install huggingface_hub if not available
print_status "Checking huggingface_hub installation..."
python3 -c "import huggingface_hub" 2>/dev/null || {
    print_status "Installing huggingface_hub..."
    pip3 install huggingface_hub
}

# Download LLaVA-7B-Lightening-v1-1 model
print_status "Downloading $MODEL_NAME model from Hugging Face..."
print_status "Repository: $HF_REPO_ID"
print_status "Destination: $MODEL_DIR"

python3 -c "
from huggingface_hub import snapshot_download
import os

try:
    print('Starting download...')
    model_path = snapshot_download(
        repo_id='$HF_REPO_ID',
        local_dir='$MODEL_DIR',
        local_dir_use_symlinks=False,
        resume_download=True
    )
    print(f'Model downloaded successfully to: {model_path}')
except Exception as e:
    print(f'Error downloading model: {e}')
    print('Creating placeholder directory...')
    os.makedirs('$MODEL_DIR', exist_ok=True)
    with open('$MODEL_DIR/README.md', 'w') as f:
        f.write('# $MODEL_NAME\\n\\nModel download failed. Please download manually.\\n')
    print('Placeholder directory created')
    exit(1)
"

if [ $? -eq 0 ]; then
    print_success "Model downloaded successfully!"
    
    # Show model information
    print_status "Model information:"
    echo "  - Model: $MODEL_NAME"
    echo "  - Location: $MODEL_DIR"
    echo "  - Repository: https://huggingface.co/$HF_REPO_ID"
    
    # Show directory contents
    print_status "Downloaded files:"
    ls -la "$MODEL_DIR"
    
    # Show disk usage
    print_status "Disk usage:"
    du -sh "$MODEL_DIR"
    
else
    print_error "Model download failed!"
    print_warning "A placeholder directory was created at: $MODEL_DIR"
    print_status "You can try downloading manually or check your internet connection."
    exit 1
fi

print_success "Model download completed!"
echo ""
print_status "To use this model in Docker, the downloads directory will be mounted automatically."
print_status "The model will be available at /downloads/$MODEL_NAME inside the container."
echo ""
print_status "Next steps:"
echo "  1. Build the Docker container: docker compose build"
echo "  2. Start the container: docker compose up -d"
echo "  3. Access the container: docker exec -it video-chatgpt-container bash"
echo ""
print_status "Note: Download your own demo videos and place them in ./videos/ directory"
print_status "The videos will be mounted to /videos/ inside the container"
