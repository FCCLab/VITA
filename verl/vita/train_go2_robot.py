#!/usr/bin/env python3
"""
Training script for GO2 Robot with VITA model

This script trains the VITA multimodal model specifically for GO2 robot control
using the custom GO2 robot dataset.
"""

import os
import sys
import json
import torch
import logging
from dataclasses import dataclass, field
from typing import Optional, Dict, Any

import transformers
from transformers import (
    HfArgumentParser,
    TrainingArguments,
    Trainer,
    AutoTokenizer,
    AutoModelForCausalLM,
    DataCollatorForLanguageModeling
)

# Add VITA to path
sys.path.insert(0, '/home/tuannv/vlaa/3thrdparties/VITA')

from vita.model.builder import load_pretrained_model
from vita.util.mm_utils import get_model_name_from_path
from go2_robot_data_loader import (
    GO2DataArguments,
    GO2RobotDataset,
    create_go2_data_collator,
    load_go2_datasets,
    print_dataset_statistics
)


@dataclass
class ModelArguments:
    """Arguments for model configuration."""
    model_name_or_path: str = field(
        default="/home/tuannv/vlaa/models/VITA-1.5",
        metadata={"help": "Path to pretrained model or model identifier from huggingface.co/models"}
    )
    model_type: str = field(
        default="qwen2p5_instruct",
        metadata={"help": "Model type for VITA"}
    )
    vision_tower: Optional[str] = field(
        default=None,
        metadata={"help": "Vision tower model path"}
    )
    freeze_backbone: bool = field(
        default=False,
        metadata={"help": "Whether to freeze the backbone model"}
    )
    tune_mm_mlp_adapter: bool = field(
        default=False,
        metadata={"help": "Whether to tune the multimodal MLP adapter"}
    )
    freeze_mm_mlp_adapter: bool = field(
        default=False,
        metadata={"help": "Whether to freeze the multimodal MLP adapter"}
    )


@dataclass
class GO2TrainingArguments(TrainingArguments):
    """Extended training arguments for GO2 robot training."""
    remove_unused_columns: bool = field(default=False)
    freeze_mm_mlp_adapter: bool = field(default=False)
    mpt_attn_impl: str = field(default="triton")
    model_max_length: int = field(
        default=2048,
        metadata={"help": "Maximum sequence length."}
    )
    double_quant: bool = field(
        default=True,
        metadata={"help": "Compress the quantization statistics through double quantization."}
    )
    quant_type: str = field(
        default="nf4",
        metadata={"help": "Quantization data type to use. Should be one of `fp4` or `nf4`."}
    )
    bits: int = field(
        default=16,
        metadata={"help": "How many bits to use."}
    )
    lora_enable: bool = False
    lora_r: int = 64
    lora_alpha: int = 16
    lora_dropout: float = 0.05
    lora_weight_path: str = ""
    lora_bias: str = "none"
    mm_projector_lr: Optional[float] = None
    group_by_modality_length: bool = field(default=False)


def setup_logging():
    """Setup logging configuration."""
    logging.basicConfig(
        format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
        datefmt="%m/%d/%Y %H:%M:%S",
        level=logging.INFO,
    )
    logger = logging.getLogger(__name__)
    return logger


def load_model_and_tokenizer(model_args: ModelArguments, training_args: GO2TrainingArguments):
    """Load the VITA model and tokenizer."""
    logger = logging.getLogger(__name__)
    
    # Get model name
    model_name = get_model_name_from_path(model_args.model_name_or_path)
    
    # Load tokenizer
    tokenizer = AutoTokenizer.from_pretrained(
        model_args.model_name_or_path,
        cache_dir=None,
        model_max_length=training_args.model_max_length,
        padding_side="right",
        use_fast=True,
    )
    
    if tokenizer.unk_token is not None and tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.unk_token
    
    # Load model
    tokenizer, model, image_processor, context_len = load_pretrained_model(
        model_path=model_args.model_name_or_path,
        model_base=None,
        model_name=model_name,
        model_type=model_args.model_type,
        device_map="auto",
        device="cuda" if torch.cuda.is_available() else "cpu"
    )
    
    model.config.use_cache = False
    
    if model_args.freeze_backbone:
        model.model.requires_grad_(False)
    
    if training_args.bits in [4, 8]:
        from peft import prepare_model_for_kbit_training
        model.config.torch_dtype = (
            torch.float32 if training_args.fp16 else (torch.bfloat16 if training_args.bf16 else torch.float32)
        )
        model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=training_args.gradient_checkpointing)
    
    if training_args.lora_enable:
        from peft import LoraConfig, get_peft_model
        lora_config = LoraConfig(
            r=training_args.lora_r,
            lora_alpha=training_args.lora_alpha,
            target_modules=["q_proj", "v_proj"],
            lora_dropout=training_args.lora_dropout,
            bias=training_args.lora_bias,
            task_type="CAUSAL_LM",
        )
        if training_args.bits == 16:
            if training_args.bf16:
                model.to(torch.bfloat16)
            if training_args.fp16:
                model.to(torch.float16)
        logger.info("Adding LoRA adapters...")
        model = get_peft_model(model, lora_config)
    
    # Initialize vision modules
    model.get_model().initialize_vision_modules(model_args=model_args)
    
    # Set up vision tower
    vision_tower = model.get_vision_tower()
    vision_tower.to(
        dtype=torch.bfloat16 if training_args.bf16 else torch.float16,
        device=training_args.device
    )
    
    # Set up data arguments
    data_args = GO2DataArguments()
    data_args.image_processor = vision_tower.image_processor
    model.config.image_aspect_ratio = data_args.image_aspect_ratio
    model.config.tokenizer_padding_side = tokenizer.padding_side
    model.config.tokenizer_model_max_length = tokenizer.model_max_length
    
    return model, tokenizer, data_args


def main():
    """Main training function."""
    logger = setup_logging()
    
    # Parse arguments
    parser = HfArgumentParser((ModelArguments, GO2DataArguments, GO2TrainingArguments))
    model_args, data_args, training_args = parser.parse_args_into_dataclasses()
    
    logger.info("=== GO2 Robot Training with VITA ===")
    logger.info(f"Model: {model_args.model_name_or_path}")
    logger.info(f"Output: {training_args.output_dir}")
    logger.info(f"Dataset: {data_args.dataset_use}")
    
    # Load model and tokenizer
    model, tokenizer, data_args = load_model_and_tokenizer(model_args, training_args)
    
    # Load datasets
    datasets = load_go2_datasets(tokenizer, data_args)
    
    # Print dataset statistics
    print_dataset_statistics(datasets['full'])
    
    # Create data collator
    data_collator = create_go2_data_collator(tokenizer)
    
    # Create trainer
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=datasets['train'],
        eval_dataset=datasets['validation'],
        tokenizer=tokenizer,
        data_collator=data_collator,
    )
    
    # Start training
    logger.info("Starting training...")
    trainer.train()
    
    # Save the model
    logger.info("Saving model...")
    trainer.save_model()
    tokenizer.save_pretrained(training_args.output_dir)
    
    logger.info("Training completed!")


if __name__ == "__main__":
    main()
