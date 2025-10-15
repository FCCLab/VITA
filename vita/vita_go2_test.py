#!/usr/bin/env python3
"""
GO2 Test Predefined Actions
Loads VITA-1.5 model and tests predefined robot actions
Usage:
    python go2_test_predefined_action.py          # Run all test cases
    python go2_test_predefined_action.py -t 10    # Run test case 10
    python go2_test_predefined_action.py -t 1,3,5 # Run test cases 1, 3, and 5
"""

import sys
import os
import torch
import time
import argparse
import glob
from transformers import TextStreamer

# Ensure the VITA repo is on PYTHONPATH
sys.path.insert(0, "/workspace/3thrdparties/VITA")

from vita.model.builder import load_pretrained_model
from vita.util.mm_utils import get_model_name_from_path
from vita.conversation import conv_templates, SeparatorStyle
from vita.util.mm_utils import KeywordsStoppingCriteria


def load_model():
    """Load the VITA-1.5 model and return tokenizer, model, and image processor"""
    model_path = "/workspace/vita/outputs/vita1.5"
    
    # Find all checkpoint directories in the model_path
    checkpoint_dirs = glob.glob(os.path.join(model_path, "checkpoint-*"))
    
    if checkpoint_dirs:
        # Extract checkpoint numbers and sort
        def extract_ckpt_num(ckpt_path):
            try:
                return int(os.path.basename(ckpt_path).split('-')[-1])
            except Exception:
                return -1
        
        checkpoint_dirs = sorted(checkpoint_dirs, key=extract_ckpt_num)
        latest_ckpt = checkpoint_dirs[-1]
        model_path = latest_ckpt
    
    print(f"Using model path: {model_path}")
    
    model_name = get_model_name_from_path(model_path)
    
    # Load tokenizer, model, and image processor
    tokenizer, model, image_processor, _ = load_pretrained_model(
        model_path=model_path,
        model_base=None,
        model_name=model_name,
        model_type="qwen2p5_instruct",
        device_map="auto",
        device="cuda"
    )
    
    model.eval()
    print("VITA-1.5 model loaded and set to eval mode.")
    
    return tokenizer, model, image_processor


def generate_text(conv, tokenizer, model):
    """Generate text response using the model"""
    prompt = conv.get_prompt("lang")
    print(f"Prompt: {prompt}")
    
    # Tokenize
    input_ids = tokenizer.encode(prompt, return_tensors="pt").to(model.device)
    
    # Set up stopping criteria
    stop_str = conv.sep if conv.sep_style != SeparatorStyle.TWO else conv.sep2
    keywords = [stop_str]
    stopping_criteria = KeywordsStoppingCriteria(keywords, tokenizer, input_ids)
    
    streamer = TextStreamer(tokenizer, skip_prompt=True, skip_special_tokens=True)
    
    # Generate with streaming
    start_time = time.time()
    with torch.no_grad():
        model.generate(
            inputs=input_ids,
            images=None,
            audios=None,
            sf_masks=None,
            streamer=streamer,
            max_new_tokens=1024,
            do_sample=False,
            temperature=0.01,
            use_cache=True,
            stopping_criteria=[stopping_criteria],
        )
    
    infer_time = time.time() - start_time
    print(f"\n" + "-" * 50)
    print(f"Time consumed: {infer_time:.2f} seconds")
    return infer_time


def get_predefined_actions():
    """Return list of predefined test actions"""
    return [
        "Can you tell me your name",
        "Move forward 2 meters",
        "Turn left 90 degrees",
        "Turn right 90 degrees",
        "Move backward 1 meter",
        "Sit down",
        "Stand up",
        "Walk in a circle",
        "Jump",
        "Lie down",
        "Shake your head",
        "Nod your head",
        "Move forward 3 meters",
        "Turn around",
        "Walk sideways to the left",
        "Walk sideways to the right",
        "Move forward slowly",
        "Stop moving",
        "Look around",
        "Follow me",
        "Come here",
        "Go to the corner",
        "Dance",
        "Play dead",
        "High five",
        "Wave hello",
        "Bow",
        "Stretch",
        "Run in place",
        "Walk backwards in a circle"
    ]


def run_test_case(action, tokenizer, model, test_num):
    """Run a single test case"""
    print(f"\n{'='*60}")
    print(f"TEST CASE {test_num}: {action}")
    print(f"{'='*60}")
    
    conv = conv_templates["mixtral_two"].copy()
    conv.system[0] = ""
    conv.system[1] = ""
    conv.system[2] = ""
    conv.append_message(conv.roles[0], action)
    conv.append_message(conv.roles[1], None)
    
    try:
        infer_time = generate_text(conv.copy(), tokenizer, model)
        return True, infer_time
    except Exception as e:
        print(f"Error in test case {test_num}: {str(e)}")
        return False, 0.0


def parse_test_cases(test_case_arg, total_actions):
    """Parse test case argument which can be a single number or comma-separated list"""
    if test_case_arg is None:
        return list(range(total_actions))
    
    try:
        # Split by comma and convert to integers
        test_cases = [int(x.strip()) for x in test_case_arg.split(',')]
        
        # Validate range
        for test_case in test_cases:
            if test_case < 1 or test_case > total_actions:
                print(f"Error: Test case {test_case} is out of range (1-{total_actions})")
                return None
        
        # Convert to 0-based indices and remove duplicates while preserving order
        test_indices = []
        for test_case in test_cases:
            idx = test_case - 1
            if idx not in test_indices:
                test_indices.append(idx)
        
        return test_indices
    except ValueError:
        print(f"Error: Invalid test case format '{test_case_arg}'. Use numbers separated by commas (e.g., '1,3,5' or '10')")
        return None


def main():
    """Main function to run predefined action tests"""
    parser = argparse.ArgumentParser(description="Test GO2 robot with predefined actions")
    parser.add_argument("-t", "--test_case", type=str, default=None,
                       help="Test case number(s) to run. Can be a single number (e.g., '10') or comma-separated list (e.g., '1,3,5'). Default: all")
    args = parser.parse_args()
    
    print("GO2 Predefined Action Test Suite")
    print("=" * 50)
    
    # Load model
    try:
        tokenizer, model, image_processor = load_model()
    except Exception as e:
        print(f"Failed to load model: {str(e)}")
        return 1
    
    # Get predefined actions
    actions = get_predefined_actions()
    total_actions = len(actions)
    
    # Parse test cases
    test_indices = parse_test_cases(args.test_case, total_actions)
    if test_indices is None:
        return 1
    
    # Print what tests will be run
    if len(test_indices) == total_actions:
        print(f"Running all {total_actions} test cases")
    elif len(test_indices) == 1:
        test_num = test_indices[0] + 1
        print(f"Running test case {test_num}: {actions[test_indices[0]]}")
    else:
        test_nums = [i + 1 for i in test_indices]
        print(f"Running test cases {test_nums}: {len(test_indices)} tests")
    
    # Run tests
    successful_tests = 0
    total_time = 0.0
    failed_tests = []
    
    print(f"\nStarting test execution...")
    start_time = time.time()
    
    for i in test_indices:
        action = actions[i]
        success, infer_time = run_test_case(action, tokenizer, model, i + 1)
        
        if success:
            successful_tests += 1
            total_time += infer_time
        else:
            failed_tests.append(i + 1)
    
    # Print summary
    total_execution_time = time.time() - start_time
    print(f"\n{'='*60}")
    print("TEST SUMMARY")
    print(f"{'='*60}")
    print(f"Total tests run: {len(test_indices)}")
    print(f"Successful tests: {successful_tests}")
    print(f"Failed tests: {len(failed_tests)}")
    if failed_tests:
        print(f"Failed test numbers: {failed_tests}")
    print(f"Total inference time: {total_time:.2f} seconds")
    print(f"Total execution time: {total_execution_time:.2f} seconds")
    print(f"Average inference time per test: {total_time/successful_tests:.2f} seconds" if successful_tests > 0 else "N/A")
    
    return 0 if len(failed_tests) == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
