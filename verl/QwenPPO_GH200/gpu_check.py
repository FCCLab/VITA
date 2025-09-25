#!/usr/bin/env python3
"""
GPU Version Check Script
Checks CUDA, cuDNN, PyTorch, and GPU hardware information
"""

import sys
import subprocess
import platform
import re

def run_command(cmd):
    """Run a command and return its output"""
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        return result.stdout.strip() if result.returncode == 0 else f"Error: {result.stderr.strip()}"
    except Exception as e:
        return f"Error: {str(e)}"


def create_summary_table():
    """Create a summary table of all GPU-related information"""

    # Collect information
    info = {}
    
    # System info
    print("- Checking system information...")
    info['System'] = {
        'Platform': platform.platform(),
        'Architecture': f"{platform.architecture()[0]} ({platform.machine()})",
        'Python': f"{sys.version.split()[0]}"
    }
    
    # Python version check
    print("- Checking Python version...")
    python_version = sys.version_info
    python_version_str = f"{python_version.major}.{python_version.minor}.{python_version.micro}"
    python_version_check = "✓ Python 3.10" if python_version[:2] == (3, 10) else f"⚠ Expected Python 3.10, found {python_version_str}"
    
    info['Python Version'] = {
        'Version': python_version_str,
        'Full Version': sys.version.split('\n')[0],
        'Check': python_version_check,
        'Executable': sys.executable,
        'Path': sys.path[0] if sys.path else "Unknown"
    }
    
    # GPU and CUDA info (single nvidia-smi command)
    print("- Checking GPU hardware and CUDA...")
    nvidia_smi_output = run_command("nvidia-smi")
    
    # Extract GPU info and CUDA version from single nvidia-smi output
    if "Error" not in nvidia_smi_output:
        # Get GPU name, driver version, and memory using query
        gpu_query = run_command("nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader,nounits")
        if "Error" not in gpu_query:
            gpu_info = gpu_query.split(',')
            info['GPU Hardware'] = {
                'Name': gpu_info[0].strip(),
                'Driver Version': gpu_info[1].strip(),
                'Memory': f"{int(gpu_info[2].strip()) / 1024:.1f} GB"
            }
        
        # Extract CUDA version from nvidia-smi output
        cuda_match = re.search(r'CUDA Version: (\d+\.\d+)', nvidia_smi_output)
        cuda_version = cuda_match.group(1) if cuda_match else "Unknown"
    else:
        cuda_version = "Unknown"
    
    # CUDA NVCC info
    print("- Checking CUDA installation...")
    nvcc_version = run_command("nvcc --version 2>/dev/null | grep 'release' | sed 's/.*release \\([0-9.]*\\).*/\\1/'")
    
    info['CUDA'] = {
        'NVCC Version': nvcc_version if "Error" not in nvcc_version else "Not found",
        'CUDA Version': cuda_version if "Error" not in cuda_version and cuda_version else "Unknown",
        'Driver Support': cuda_version if "Error" not in cuda_version and cuda_version else "Unknown"
    }
    
    # cuDNN info
    print("- Checking cuDNN installation...")
    # Check multiple possible cuDNN version file locations
    cudnn_locations = [
        "/usr/include/cudnn_version_v9.h",
        "/usr/include/cudnn_version.h", 
        "/usr/local/cuda/include/cudnn_version.h",
        "/usr/local/cuda/include/cudnn_version_v9.h"
    ]
    
    cudnn_version = "Not installed"
    for location in cudnn_locations:
        cudnn_header = run_command(f"cat {location} 2>/dev/null | grep -E 'CUDNN_MAJOR|CUDNN_MINOR|CUDNN_PATCHLEVEL' | sed 's/.*\\([0-9]*\\).*/\\1/' | tr '\\n' '.' | sed 's/\\.$//'")
        if "Error" not in cudnn_header and cudnn_header and cudnn_header != "":
            cudnn_version = cudnn_header
            break
    
    info['cuDNN'] = {
        'Version': cudnn_version
    }
    
    # PyTorch info
    print("- Checking PyTorch installation...")
    try:
        import torch
        info['PyTorch'] = {
            'Version': torch.__version__,
            'CUDA Available': str(torch.cuda.is_available()),
            'CUDA Version': torch.version.cuda if torch.cuda.is_available() else "N/A",
            'GPU Count': str(torch.cuda.device_count()) if torch.cuda.is_available() else "0"
        }
        
        # Add cuDNN info to PyTorch section
        if hasattr(torch.backends, 'cudnn'):
            if torch.backends.cudnn.is_available():
                info['PyTorch']['cuDNN Version'] = str(torch.backends.cudnn.version())
                info['PyTorch']['cuDNN Enabled'] = str(torch.backends.cudnn.enabled)
            else:
                info['PyTorch']['cuDNN Version'] = "Not available"
                info['PyTorch']['cuDNN Enabled'] = "False"
        else:
            info['PyTorch']['cuDNN Version'] = "Not supported"
            info['PyTorch']['cuDNN Enabled'] = "N/A"
            
    except ImportError:
        info['PyTorch'] = {
            'Version': "Not installed",
            'CUDA Available': "N/A",
            'CUDA Version': "N/A",
            'GPU Count': "N/A",
            'GPU Count': "N/A",
            'cuDNN Version': "N/A",
            'cuDNN Enabled': "N/A"
        }
    
    # vLLM info
    print("- Checking vLLM installation...")
    try:
        import vllm
        
        vllm_info = {
            'Version': vllm.__version__,
        }

        try:
            from vllm.engine.llm_engine import LLMEngine
            vllm_info['Engine Available'] = "Yes"
        except Exception as e:
            print(f"  Error importing vLLM engine: {e}")
            vllm_info['Engine Available'] = f"Error: {str(e)}"
            
        info['vLLM'] = vllm_info
        
    except ImportError as e:
        print(f"  Error: vLLM not installed: {e}")
        info['vLLM'] = {
            'Version': "Not installed",
            'Engine Available': "N/A"
        }
    
    # VERL info
    print("- Checking VERL installation...")
    try:
        import verl
        
        verl_info = {
            'Version': verl.__version__,
        }
        
        # Check VERL components
        try:
            from verl import PPOConfig
            verl_info['PPO Config Available'] = "Yes"
        except Exception as e:
            print(f"  Error importing VERL PPO config: {e}")
            verl_info['PPO Config Available'] = f"Error: {str(e)}"
        
        try:
            from verl import PPO
            verl_info['PPO Available'] = "Yes"
        except Exception as e:
            print(f"  Error importing VERL PPO: {e}")
            verl_info['PPO Available'] = f"Error: {str(e)}"
        
        try:
            from verl import RLHFConfig
            verl_info['RLHF Config Available'] = "Yes"
        except Exception as e:
            print(f"  Error importing VERL RLHF config: {e}")
            verl_info['RLHF Config Available'] = f"Error: {str(e)}"
            
        info['VERL'] = verl_info
        
    except ImportError as e:
        print(f"  Error: VERL not installed: {e}")
        info['VERL'] = {
            'Version': "Not installed",
            'PPO Config Available': "N/A",
            'PPO Available': "N/A",
            'RLHF Config Available': "N/A"
        }
    
    # Other packages
    print("- Checking other ML packages...")
    packages_status = {}
    for package in ['tensorflow', 'tensorrt', 'onnx', 'transformers']:
        try:
            if package == 'tensorflow':
                import tensorflow as tf
                packages_status[package] = tf.__version__
            elif package == 'tensorrt':
                import tensorrt
                packages_status[package] = tensorrt.__version__
            elif package == 'onnx':
                import onnx
                packages_status[package] = onnx.__version__
            elif package == 'transformers':
                import transformers
                packages_status[package] = transformers.__version__
        except ImportError:
            packages_status[package] = "Not installed"
    
    info['Other Packages'] = packages_status
    
    # Print table
    print("\n" + "=" * 80)
    print("GPU VERSION SUMMARY")
    print("=" * 80)
    print(f"{'Component':<20} {'Property':<25} {'Value':<35}")
    print("-" * 80)
    
    for i, (component, properties) in enumerate(info.items()):
        if isinstance(properties, dict):
            first = True
            for prop, value in properties.items():
                if first:
                    print(f"{component:<20} {prop:<25} {str(value):<35}")
                    first = False
                else:
                    print(f"{'':<20} {prop:<25} {str(value):<35}")
        else:
            print(f"{component:<20} {'':<25} {str(properties):<35}")
        
        # Add separator between components (except after the last one)
        if i < len(info) - 1:
            print("-" * 80)
    
    print("-" * 80)

def main():
    """Main function to run all checks"""
    create_summary_table()

if __name__ == "__main__":
    main()
