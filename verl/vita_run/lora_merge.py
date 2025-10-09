#! /usr/bin/env python

import os
import sys
import glob

sys.path.insert(0, "/workspace/3thrdparties/VITA")

from peft import PeftModel
from vita.model.builder import load_pretrained_model
from vita.util.mm_utils import get_model_name_from_path


lora_model_path = "/workspace/verl/vita/outputs/vita1.5"
# Find all checkpoint directories in the model_path
checkpoint_dirs = glob.glob(os.path.join(lora_model_path, "checkpoint-*"))
if checkpoint_dirs:
    # Extract checkpoint numbers and sort
    def extract_ckpt_num(ckpt_path):
        try:
            return int(os.path.basename(ckpt_path).split('-')[-1])
        except Exception:
            return -1

    checkpoint_dirs = sorted(checkpoint_dirs, key=extract_ckpt_num)
    latest_ckpt = checkpoint_dirs[-1]
    lora_model_path = latest_ckpt
print(f"Using model path: {lora_model_path}")

# Force the model name to contain "lora" so it goes through the LoRA loading path
lora_model_name = "lora_" + get_model_name_from_path(lora_model_path)

# Set the base model path for LoRA merging
base_model_path = "/workspace/verl/vita/models/VITA-1.5"
print(f"Using base model: {base_model_path}")
print(f"Using LoRA model name: {lora_model_name}")

# Load tokenizer, model, and image processor; model_type matches VITA-1.5 default (Qwen2.5 instruct)
# device_map="auto" will distribute across available GPUs/CPU
# For LoRA models, we need to provide the base model path
tokenizer, model, image_processor, _ = load_pretrained_model(
    model_path=lora_model_path,
    model_base=base_model_path,
    model_name=lora_model_name,
    model_type="qwen2p5_instruct",
    device_map="auto",
    device="cuda"
)

print("VITA-1.5 model loaded")

# Merge LoRA weights into base model
print("Merging LoRA weights into base model...")
merged_model = model.merge_and_unload()
print("LoRA weights merged successfully")

latest_model_path = os.path.join(os.path.dirname(lora_model_path), "merged_vita1.5")
print(f"Saving merged model to {latest_model_path}")

# Save the merged model (this will include config.json and all model files)
merged_model.save_pretrained(latest_model_path)
# Also save the tokenizer
tokenizer.save_pretrained(latest_model_path)
print("Model and tokenizer saved successfully")

