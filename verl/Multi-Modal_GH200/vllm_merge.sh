#!/bin/bash

python3 -m verl.model_merger merge \
    --backend fsdp \
    --local_dir checkpoints/verl_grpo_example_geo3k/qwen2_5_vl_3b_function_rm_vllm_1gpu/global_step_120/actor \
    --target_dir checkpoints/verl_grpo_example_geo3k/qwen2_5_vl_3b_function_rm_vllm_1gpu/global_step_120/actor/huggingface
