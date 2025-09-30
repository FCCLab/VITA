#!/bin/bash

# =============================================================================
# VITA Continue Training Script - Simple Approach (Fixed Compatibility)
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
OUTPUT_DIR_FT=${OUTPUT_DIR}/llava-s3-finetune_task_neg_gh200_simple
mkdir -p ${OUTPUT_DIR_FT}

# Set default output directory if not provided
if [ -z "$OUTPUT_DIR" ]; then
    datetime=$(date +"%Y%m%d_%H%M%S")
    OUTPUT_DIR="./output_${datetime}"
    echo "[strongSwan] 00[DMN] No output directory provided, using default: ${OUTPUT_DIR}"
fi

echo "Starting VITA training on GH200 (Simple Approach)..."
echo "Output directory: ${OUTPUT_DIR_FT}"
echo "Model type: ${MODEL_TYPE}"

# =============================================================================
# Training Execution
# =============================================================================

# Use the simple training script that works
torchrun $DISTRIBUTED_ARGS /workspace/3thrdparties/VITA/vita/train/train.py \
    --deepspeed /workspace/verl/vita/zero3_cpu_offload.json \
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
    --output_dir ${OUTPUT_DIR_FT} \
    --num_train_epochs 1 \
    --per_device_train_batch_size 1 \
    --per_device_eval_batch_size 1 \
    --gradient_accumulation_steps 4 \
    --save_strategy "steps" \
    --save_steps 200 \
    --save_total_limit 2 \
    --learning_rate 1e-5 \
    --weight_decay 0. \
    --warmup_ratio 0.03 \
    --lr_scheduler_type "cosine" \
    --logging_steps 1 \
    --tf32 True \
    --gradient_checkpointing True \
    --dataloader_num_workers 2 \
    --lazy_preprocess True \
    --report_to none \
    --resume_from_checkpoint False \
    2>&1 | tee -a ${OUTPUT_DIR_FT}/log_gh200_simple.txt && echo "Training completed successfully!"

echo "Training finished. Check logs at: ${OUTPUT_DIR_FT}/log_gh200_simple.txt"
