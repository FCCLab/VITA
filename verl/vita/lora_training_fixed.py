#!/usr/bin/env python3
"""
Fixed LoRA training script for VITA with Qwen2 compatibility
"""

import logging
import os
import pathlib
import random
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import torch
import transformers
from transformers import set_seed

from vita import conversation as conversation_lib
from vita.model import *
from vita.train.vita_trainer import VITATrainer
from vita.util.data_utils_video_audio_neg_patch import make_supervised_data_module, DataArguments

def set_random_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    set_seed(seed)

set_random_seed(42)

local_rank = None

def rank0_print(*args):
    if local_rank == 0:
        print(*args)

@dataclass
class ModelArguments:
    model_name_or_path: Optional[str] = field(default=None)
    model_type: Optional[str] = field(default=None)
    version: Optional[str] = field(default=None)
    freeze_backbone: bool = field(default=False)
    tune_mm_mlp_adapter: bool = field(default=False)
    tune_audio_mlp_adapter: bool = field(default=False)
    audio_prompt_finetune: bool = field(default=False)
    audio_prompt_num: Optional[int] = field(default=None)
    audio_state_predictor_tuning: bool = field(default=False)
    vision_tower: Optional[str] = field(default=None)
    audio_encoder: Optional[str] = field(default=None)
    freeze_audio_encoder: bool = field(default=True)
    freeze_audio_encoder_adapter: bool = field(default=True)
    unfreeze_vision_tower: bool = field(default=False)
    use_s2: bool = field(default=False)
    pretrain_audio_mlp_adapter: Optional[str] = field(default=None)
    pretrain_mm_mlp_adapter: Optional[str] = field(default=None)
    mm_projector_type: Optional[str] = field(default="mlp2x_gelu")

@dataclass
class TrainingArguments(transformers.TrainingArguments):
    cache_dir: Optional[str] = field(default=None)
    optim: str = field(default="adamw_torch")
    remove_unused_columns: bool = field(default=False)
    freeze_mm_mlp_adapter: bool = field(default=False)
    mpt_attn_impl: Optional[str] = field(default="triton")
    model_max_length: int = field(
        default=1024,
        metadata={
            "help": "Maximum sequence length. Sequences will be right padded (and possibly truncated)."
        },
    )
    double_quant: bool = field(
        default=True,
        metadata={"help": "Compress the quantization statistics through double quantization."},
    )
    quant_type: str = field(
        default="nf4",
        metadata={"help": "Quantization data type to use. Should be one of `fp4` or `nf4`."},
    )
    bits: int = field(default=16, metadata={"help": "How many bits to use."})
    lora_enable: bool = False
    lora_r: int = 16
    lora_alpha: int = 32
    lora_dropout: float = 0.05
    lora_weight_path: str = ""
    lora_bias: str = "none"
    mm_projector_lr: Optional[float] = None
    group_by_modality_length: bool = field(default=False)

def find_qwen2_lora_target_modules(model):
    """Find target modules for Qwen2 LoRA training"""
    target_modules = []
    
    # Qwen2 specific target modules
    qwen2_targets = [
        "q_proj", "k_proj", "v_proj", "o_proj",  # attention
        "gate_proj", "up_proj", "down_proj",     # MLP
    ]
    
    for name, module in model.named_modules():
        # Skip multimodal components
        if any(keyword in name for keyword in ["mm_projector", "vision_tower", "vision_resampler", "audio_encoder"]):
            continue
            
        # Check if this is a target module
        if any(target in name for target in qwen2_targets):
            target_modules.append(name)
    
    rank0_print(f"Found {len(target_modules)} LoRA target modules")
    rank0_print(f"Target modules: {target_modules[:10]}...")  # Show first 10
    
    return target_modules

def train():
    global local_rank

    parser = transformers.HfArgumentParser((ModelArguments, DataArguments, TrainingArguments))
    model_args, data_args, training_args = parser.parse_args_into_dataclasses()
    local_rank = training_args.local_rank
    compute_dtype = (
        torch.float16
        if training_args.fp16
        else (torch.bfloat16 if training_args.bf16 else torch.float32)
    )

    # Load tokenizer
    assert model_args.vision_tower is not None
    if model_args.model_type in {"mixtral-8x7b", "nemo", "qwen2p5_instruct", "qwen2p5_fo_instruct"}:
        tokenizer = transformers.AutoTokenizer.from_pretrained(
            model_args.model_name_or_path,
            cache_dir=training_args.cache_dir,
            model_max_length=training_args.model_max_length,
            padding_side="right",
            use_fast=True,
        )

    if tokenizer.unk_token is not None and tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.unk_token

    if model_args.model_type == "llama3-8b":
        tokenizer.pad_token = tokenizer.eos_token

    if model_args.model_type == "mixtral-8x7b":
        dtype = torch.float16 if training_args.fp16 else torch.bfloat16
        model = VITAMixtralForCausalLM.from_pretrained(
            model_args.model_name_or_path,
            cache_dir=training_args.cache_dir,
            dtype=dtype,
            attn_implementation="flash_attention_2",
        )
    elif model_args.model_type == "nemo":
        dtype = torch.float16 if training_args.fp16 else torch.bfloat16
        model = VITAMistralForCausalLM.from_pretrained(
            model_args.model_name_or_path,
            cache_dir=training_args.cache_dir,
            dtype=dtype,
            attn_implementation="flash_attention_2",
        )
    elif model_args.model_type == "qwen2p5_instruct":
        dtype = torch.float16 if training_args.fp16 else torch.bfloat16
        model = VITAQwen2ForCausalLM.from_pretrained(
            model_args.model_name_or_path,
            cache_dir=training_args.cache_dir,
            dtype=dtype,
            attn_implementation="flash_attention_2",
        )
    elif model_args.model_type == "qwen2p5_fo_instruct":
        dtype = torch.float16 if training_args.fp16 else torch.bfloat16
        model = VITAFOQwen2ForCausalLM.from_pretrained(
            model_args.model_name_or_path,
            cache_dir=training_args.cache_dir,
            dtype=dtype,
            attn_implementation="flash_attention_2",
        )
    else:
        raise ValueError(f"Unknown Model Type {model_args.model_type}")

    model.config.use_cache = False

    if model_args.freeze_backbone:
        model.model.requires_grad_(False)

    if training_args.gradient_checkpointing:
        if hasattr(model, "enable_input_require_grads"):
            model.enable_input_require_grads()
        else:
            def make_inputs_require_grad(module, input, output):
                output.requires_grad_(True)
            model.get_input_embeddings().register_forward_hook(make_inputs_require_grad)

    # Initialize multimodal capabilities
    model.get_model().initialize_vision_modules(model_args=model_args)
    model.get_model().initialize_audio_modules(model_args=model_args)

    vision_tower = model.get_vision_tower()
    vision_tower.to(
        dtype=torch.bfloat16 if training_args.bf16 else torch.float16, device=training_args.device
    )

    audio_encoder = model.get_audio_encoder()
    audio_encoder.to(
        dtype=torch.bfloat16 if training_args.bf16 else torch.float16, device=training_args.device
    )

    data_args.image_processor = vision_tower.image_processor
    data_args.audio_processor = audio_encoder.audio_processor

    model.config.image_aspect_ratio = data_args.image_aspect_ratio
    model.config.tokenizer_padding_side = tokenizer.padding_side
    model.config.tokenizer_model_max_length = tokenizer.model_max_length

    # Configure training components
    model.config.tune_mm_mlp_adapter = (
        training_args.tune_mm_mlp_adapter
    ) = model_args.tune_mm_mlp_adapter
    if model_args.tune_mm_mlp_adapter:
        model.requires_grad_(False)
        for p in model.get_model().mm_projector.parameters():
            p.requires_grad = True

    model.config.tune_audio_mlp_adapter = (
        training_args.tune_audio_mlp_adapter
    ) = model_args.tune_audio_mlp_adapter
    if model_args.tune_audio_mlp_adapter:
        model.requires_grad_(False)
        for p in model.model.audio_encoder.adpter.parameters():
            p.requires_grad = True

    model.config.audio_prompt_finetune = (
        training_args.audio_prompt_finetune
    ) = model_args.audio_prompt_finetune
    model.config.audio_state_predictor_tuning = (
        training_args.audio_state_predictor_tuning
    ) = model_args.audio_state_predictor_tuning
    if model_args.audio_prompt_finetune or model_args.audio_state_predictor_tuning:
        model.requires_grad_(False)
        if model_args.audio_prompt_finetune:
            for p in model.model.audio_encoder.prompt_embeddings.parameters():
                p.requires_grad = True        
        if model_args.audio_state_predictor_tuning:
            for p in model.predictor_head.parameters():
                p.requires_grad = True

    model.config.freeze_mm_mlp_adapter = training_args.freeze_mm_mlp_adapter
    if training_args.freeze_mm_mlp_adapter:
        for p in model.get_model().mm_projector.parameters():
            p.requires_grad = False

    model.config.mm_projector_lr = training_args.mm_projector_lr
    model.config.use_s2 = model_args.use_s2

    model.config.unfreeze_vision_tower = (
        training_args.unfreeze_vision_tower
    ) = model_args.unfreeze_vision_tower
    if training_args.unfreeze_vision_tower:
        for p in model.get_model().vision_tower.parameters():
            p.requires_grad = True

    # Apply LoRA
    if training_args.lora_enable:
        from peft import LoraConfig, get_peft_model

        # Find target modules for Qwen2
        target_modules = find_qwen2_lora_target_modules(model)
        
        lora_config = LoraConfig(
            r=training_args.lora_r,
            lora_alpha=training_args.lora_alpha,
            target_modules=target_modules,
            lora_dropout=training_args.lora_dropout,
            bias=training_args.lora_bias,
            task_type="CAUSAL_LM",
        )
        
        if training_args.bits == 16:
            if training_args.bf16:
                model.to(torch.bfloat16)
            if training_args.fp16:
                model.to(torch.float16)
                
        rank0_print("Adding LoRA adapters...")
        model = get_peft_model(model, lora_config)

    if model_args.version in conversation_lib.conv_templates:
        conversation_lib.default_conversation = conversation_lib.conv_templates[model_args.version]
    else:
        conversation_lib.default_conversation = conversation_lib.conv_templates["default"]

    data_module = make_supervised_data_module(tokenizer=tokenizer, data_args=data_args)
    trainer = VITATrainer(model=model, processing_class=tokenizer, args=training_args, **data_module)

    if training_args.resume_from_checkpoint and list(pathlib.Path(training_args.output_dir).glob("checkpoint-*")):
        trainer.train(resume_from_checkpoint=True)
    else:
        trainer.train()
    trainer.save_state()

    model.config.use_cache = True

    if training_args.lora_enable:
        if training_args.local_rank == 0 or training_args.local_rank == -1:
            model.config.save_pretrained(training_args.output_dir)
            model.save_pretrained(training_args.output_dir)
    else:
        trainer.save_model(training_args.output_dir)

if __name__ == "__main__":
    train()
