#!/bin/bash

# =============================================================================
# VITA LoRA Training Script - Ultra Optimized for Memory
# =============================================================================

# GH200 Optimized Environment Variables
export CUDA_DEVICE_MAX_CONNECTIONS=1
export CUDA_VISIBLE_DEVICES=0  # Use single GPU for GH200
export NCCL_DEBUG=INFO
export NCCL_TIMEOUT=3600  # 1 hour timeout for local training

# GH200 specific optimizations
export NCCL_P2P_DISABLE=1  # Disable P2P for single GPU
export NCCL_IB_DISABLE=1   # Disable InfiniBand for local training
export NCCL_SOCKET_IFNAME=lo  # Use loopback for local communication

# Memory optimizations for GH200
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True,max_split_size_mb:64
export CUDA_LAUNCH_BLOCKING=0
export TORCH_CUDNN_V8_API_ENABLED=1
export CUDA_DEVICE_ORDER=PCI_BUS_ID
export OMP_NUM_THREADS=1
export MKL_NUM_THREADS=1

# Set Python path to include VITA modules
export PYTHONPATH="/workspace/3thrdparties/VITA:$PYTHONPATH"

# Disable Apex completely
export APEX_DISABLE=1
export TRANSFORMERS_NO_ADVISORY_WARNINGS=1

# Local training configuration (single node, single GPU)
DISTRIBUTED_ARGS="
    --nproc_per_node 1 \
    --nnodes 1 \
    --node_rank 0 \
    --master_addr localhost \
    --master_port 29500
"

# =============================================================================
# Training Configuration
# =============================================================================

MODEL_TYPE=qwen2p5_instruct
OUTPUT_DIR=$1

# Set default output directory if not provided
if [ -z "$OUTPUT_DIR" ]; then
    datetime=$(date +"%Y%m%d_%H%M%S")
    OUTPUT_DIR="./outputs/vita_ultra1"
    echo "[strongSwan] 00[DMN] No output directory provided, using default: ${OUTPUT_DIR}"
fi

mkdir -p ${OUTPUT_DIR}

echo "Starting VITA LoRA training on GH200 (Ultra Optimized)..."
echo "Output directory: ${OUTPUT_DIR}"
echo "Model type: ${MODEL_TYPE}"

# =============================================================================
# LoRA Training Execution
# =============================================================================

# Use the ultra optimized LoRA training script
torchrun $DISTRIBUTED_ARGS /workspace/verl/vita/lora_training_fixed.py \
    --deepspeed /workspace/verl/vita/lora_training_ultra_optimized.json \
    --model_name_or_path /root/models/VITA-1.5 \
    --model_type $MODEL_TYPE \
    --version qwen2p5_instruct \
    --dataset_use llava-instruct-150k \
    --vision_tower /root/models/InternViT-300M-448px \
    --mm_projector_type mlp2x_gelu \
    --audio_encoder /root/models/VITA-1.5/audio-encoder-Qwen2-7B-1107-weight-base-11wh-tunning \
    --freeze_audio_encoder True \
    --freeze_audio_encoder_adapter False \
    --image_aspect_ratio square \
    --bf16 True \
    --output_dir ${OUTPUT_DIR} \
    --num_train_epochs 1 \
    --per_device_train_batch_size 2 \
    --per_device_eval_batch_size 2 \
    --gradient_accumulation_steps 4 \
    --model_max_length 1024 \
    --save_strategy "steps" \
    --save_steps 50 \
    --save_total_limit 2 \
    --learning_rate 1e-4 \
    --weight_decay 0. \
    --warmup_ratio 0.03 \
    --lr_scheduler_type "cosine" \
    --logging_steps 1 \
    --tf32 True \
    --gradient_checkpointing True \
    --dataloader_num_workers 1 \
    --lazy_preprocess True \
    --report_to none \
    --resume_from_checkpoint False \
    --dataloader_pin_memory False \
    --lora_enable True \
    --lora_r 8 \
    --lora_alpha 16 \
    --lora_dropout 0.05 \
    --lora_bias none \
    2>&1 | tee -a ${OUTPUT_DIR}/log_lora_training_ultra.txt && echo "LoRA Training completed successfully!"

echo "LoRA Training finished. Check logs at: ${OUTPUT_DIR}/log_lora_training_ultra.txt"
