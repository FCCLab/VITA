#!/usr/bin/env python3
"""
Simple test script to demonstrate negative actions functionality
This script shows how the negative actions dataset can be used
"""

import json
import random

def load_negative_actions():
    """Load negative actions from the dataset"""
    try:
        with open('/home/tuannv/vlaa/vita/datasets/go2/dataset.go2.negative-actions.json', 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        print("Error: Negative actions dataset not found!")
        return []

def display_negative_action_examples():
    """Display some examples of negative actions"""
    negative_actions = load_negative_actions()
    
    if not negative_actions:
        return
    
    print("🤖 GO2 Robot Negative Actions Examples")
    print("=" * 50)
    print("These are commands that the robot cannot understand or execute:\n")
    
    # Categories of negative actions
    categories = {
        "Physical Impossibilities": [],
        "Unsupported Actions": [],
        "Dangerous/Unsafe Actions": [],
        "Technical Limitations": [],
        "Biological Impossibilities": []
    }
    
    # Categorize actions
    for action in negative_actions:
        human_input = action['conversations'][0]['value']
        robot_response = action['conversations'][1]['value']
        
        if any(word in human_input.lower() for word in ['fly', 'swim', 'climb', 'ceiling', 'wall']):
            categories["Physical Impossibilities"].append((human_input, robot_response))
        elif any(word in human_input.lower() for word in ['cook', 'drive', 'write', 'pick up', 'open']):
            categories["Unsupported Actions"].append((human_input, robot_response))
        elif any(word in human_input.lower() for word in ['attack', 'destroy', 'steal', 'jump off', 'traffic']):
            categories["Dangerous/Unsafe Actions"].append((human_input, robot_response))
        elif any(word in human_input.lower() for word in ['internet', 'hack', 'control', 'access', 'download']):
            categories["Technical Limitations"].append((human_input, robot_response))
        elif any(word in human_input.lower() for word in ['feel', 'eat', 'breathe', 'dream', 'tired']):
            categories["Biological Impossibilities"].append((human_input, robot_response))
    
    # Display examples from each category
    for category, examples in categories.items():
        if examples:
            print(f"📋 {category}:")
            # Show 2-3 examples from each category
            for i, (human_input, robot_response) in enumerate(examples[:3]):
                print(f"  {i+1}. Human: \"{human_input}\"")
                print(f"     Robot: \"{robot_response[:100]}{'...' if len(robot_response) > 100 else ''}\"")
                print()
    
    print(f"📊 Total negative actions in dataset: {len(negative_actions)}")
    print("\n💡 These examples help train the robot to:")
    print("   - Recognize its physical limitations")
    print("   - Refuse dangerous or unsafe commands")
    print("   - Understand what it cannot do")
    print("   - Provide appropriate explanations for limitations")

def show_random_negative_examples(count=5):
    """Show random negative action examples"""
    negative_actions = load_negative_actions()
    
    if not negative_actions:
        return
    
    print(f"\n🎲 Random {count} Negative Action Examples:")
    print("-" * 40)
    
    random_actions = random.sample(negative_actions, min(count, len(negative_actions)))
    
    for i, action in enumerate(random_actions, 1):
        human_input = action['conversations'][0]['value']
        robot_response = action['conversations'][1]['value']
        
        print(f"{i}. Human: \"{human_input}\"")
        print(f"   Robot: \"{robot_response}\"")
        print()

if __name__ == "__main__":
    display_negative_action_examples()
    show_random_negative_examples(3)
