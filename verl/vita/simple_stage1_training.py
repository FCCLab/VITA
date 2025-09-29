#!/usr/bin/env python3
"""
Simple Stage 1 training script that bypasses Apex issues
"""

import sys
import os
import torch
import transformers
from transformers import HfArgumentParser, Trainer, TrainingArguments
from transformers import AutoTokenizer, AutoModel
import json
from PIL import Image
import copy

# Add VITA to Python path
sys.path.insert(0, '/workspace/3thrdparties/VITA')

# Import VITA components
from vita.train.train import ModelArguments, DataArguments
from vita.model import VITAQwen2ForCausalLM

def main():
    # Parse arguments
    parser = HfArgumentParser((ModelArguments, DataArguments, TrainingArguments))
    model_args, data_args, training_args = parser.parse_args_into_dataclasses()
    
    print("=== VITA Stage 1 Training (Simple) ===")
    print(f"Model: {model_args.model_name_or_path}")
    print(f"Vision Tower: {model_args.vision_tower}")
    print(f"Output: {training_args.output_dir}")
    
    # Load tokenizer
    tokenizer = AutoTokenizer.from_pretrained(
        model_args.model_name_or_path,
        cache_dir=None,
        model_max_length=6200,
        padding_side="right",
        use_fast=True,
    )
    
    if tokenizer.unk_token is not None and tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.unk_token
    
    # Load model
    torch_dtype = torch.float16 if training_args.fp16 else torch.bfloat16
    model = VITAQwen2ForCausalLM.from_pretrained(
        model_args.model_name_or_path,
        cache_dir=None,
        torch_dtype=torch_dtype,
        attn_implementation="flash_attention_2",
    )
    
    # Initialize vision modules
    model.get_model().initialize_vision_modules(model_args=model_args)
    
    # Set up vision tower
    vision_tower = model.get_vision_tower()
    vision_tower.to(
        dtype=torch.bfloat16 if training_args.bf16 else torch.float16, 
        device=training_args.device
    )
    
    # Set up data arguments
    data_args.image_processor = vision_tower.image_processor
    model.config.image_aspect_ratio = data_args.image_aspect_ratio
    model.config.tokenizer_padding_side = tokenizer.padding_side
    
    # Create a simple dataset
    class SimpleDataset(torch.utils.data.Dataset):
        def __init__(self, data_path, tokenizer, image_processor, max_samples=1000):
            self.tokenizer = tokenizer
            self.image_processor = image_processor
            
            # Load a subset of data for testing
            with open(data_path, 'r') as f:
                self.data = json.load(f)[:max_samples]
            
            print(f"Loaded {len(self.data)} samples")
        
        def __len__(self):
            return len(self.data)
        
        def __getitem__(self, idx):
            sample = self.data[idx]
            
            # Simple text processing
            conversations = sample.get('conversations', [])
            text = ""
            for conv in conversations:
                if conv['from'] == 'human':
                    text += f"Human: {conv['value']}\n"
                else:
                    text += f"Assistant: {conv['value']}\n"
            
            # Tokenize
            inputs = self.tokenizer(
                text,
                truncation=True,
                max_length=512,
                padding='max_length',
                return_tensors='pt'
            )
            
            # Create labels (same as input_ids for causal LM)
            labels = inputs['input_ids'].clone()
            
            return {
                'input_ids': inputs['input_ids'].squeeze(),
                'attention_mask': inputs['attention_mask'].squeeze(),
                'labels': labels.squeeze()
            }
    
    # Create dataset
    dataset_path = "/root/datasets/sharegpt4v/sharegpt4v_instruct_gpt4-vision_cap100k.json"
    train_dataset = SimpleDataset(dataset_path, tokenizer, data_args.image_processor, max_samples=1000)
    
    # Create data collator
    def data_collator(features):
        batch = {}
        batch['input_ids'] = torch.stack([f['input_ids'] for f in features])
        batch['attention_mask'] = torch.stack([f['attention_mask'] for f in features])
        batch['labels'] = torch.stack([f['labels'] for f in features])
        return batch
    
    # Create trainer
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=train_dataset,
        data_collator=data_collator,
        tokenizer=tokenizer,
    )
    
    # Start training
    print("Starting training...")
    trainer.train()
    
    # Save model
    print("Saving model...")
    trainer.save_model()
    
    print("Training completed successfully!")

if __name__ == "__main__":
    main()
