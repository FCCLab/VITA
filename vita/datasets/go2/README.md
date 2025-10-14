# GO2 Robot Training Datasets

This directory contains three specialized datasets for training the GO2 quadruped robot with different capabilities.

## Dataset Overview

### 1. Simple Movement Dataset (`dataset.go2.simple-movement.json`)
- **Purpose**: Parameterized robot movement commands with calculated rate and times
- **Entries**: 132 training examples
- **Content**: Forward, backward, left, right, turn movements with specific distances, durations, and degrees
- **Tool Calls**: All entries include movement tool calls with calculated rate and times based on movement parameters
- **Sample Commands**: 
  - "Can you move forward for 2 meters?"
  - "Please turn right 90 degrees"
  - "Move backward 1 meter"
  - "Circle clockwise for 1 circle"

### 2. Self-Identification Dataset (`dataset.go2.self-identification.json`)
- **Purpose**: Robot identity and comprehensive self-description
- **Entries**: 140 training examples
- **Content**: Questions about robot identity, capabilities, technical specifications, and Unitree GO2 EDU information
- **Tool Calls**: No tool calls (conversational only)
- **Sample Questions**:
  - "Who are you?"
  - "What can you do?"
  - "How much do you cost?"
  - "What sensors do you have?"
  - "Can you be programmed?"

- **Question Categories**:
  - **Simple Greetings** (20 questions): Hello, Hi, Good morning, How are you, etc.
  - **Tell Me Questions** (20 questions): Tell me about yourself, capabilities, sensors, etc.
  - Basic Robot Information (4 questions)
  - Physical Specifications (4 questions) 
  - Technical Capabilities (4 questions)
  - Educational Features (4 questions)
  - Movement and Actions (4 questions)
  - Connectivity and Control (4 questions)
  - Safety and Durability (4 questions)
  - Cost and Availability (2 questions)
  - **Advanced Technical Specifications** (10 questions)
  - **Advanced Movement and Locomotion** (10 questions)
  - **Advanced AI and Learning Capabilities** (10 questions)
  - **Advanced Applications and Use Cases** (10 questions)
  - **Advanced Technical Scenarios and Edge Cases** (10 questions)

- **Advanced Question Types**:
  - **Technical Deep-Dive**: Torque specifications, control frequencies, sensor fusion algorithms
  - **Complex Scenarios**: Multi-robot coordination, sensor failures, extreme conditions
  - **AI Capabilities**: Machine learning, natural language processing, adaptive behavior
  - **Real-World Applications**: Search & rescue, healthcare, agriculture, security
  - **Edge Cases**: Communication loss, conflicting commands, privacy concerns

### 3. Predefined Action Dataset (`dataset.go2.predefined-action.json`)
- **Purpose**: Special robot actions and behaviors, including multiple action sequences
- **Entries**: 152 training examples
- **Content**: 
  - Single actions: Dance, greet, stretch, shake hands, show love, pounce, jump, sit, stand
  - Multiple action sequences: Greet+dance, stretch+sit, dance+love, greet+shake hands, jump+pounce, stand+stretch
  - Complex routines: Three and four-action sequences
  - Complex scenarios: User corrections, interruptions, clarifications, apologies
- **Tool Calls**: All entries include action tool calls with specific key codes
- **Sample Commands**:
  - "Can you dance?"
  - "Please greet me"
  - "Show me some love"
  - "Can you greet me and then dance?"
  - "No, you are not dancing, you are greeting, please try to dance again"

### 4. Casual Conversation Dataset (`dataset.go2.casual-conversation.json`)
- **Purpose**: Friendly, casual conversations and small talk
- **Entries**: 50 training examples
- **Content**: Compliments, greetings, personal questions, robot feelings, friendly interactions
- **Tool Calls**: No tool calls (conversational only)
- **Sample Conversations**:
  - "You are so cute!"
  - "Do you know how lovely you are?"
  - "What is the weather today?"
  - "What's up?"
  - "How are you today?"

## Dataset Structure

Each dataset follows the standard conversation format:

```json
{
  "id": "unique_identifier",
  "conversations": [
    {
      "from": "human",
      "value": "User command or question"
    },
    {
      "from": "gpt", 
      "value": "Robot response with optional tool call"
    }
  ]
}
```

## Tool Call Format

Movement and action commands include tool calls in this format:

```json
<tool_call>{
  "server": "localhost",
  "name": "wirelesscontroller",
  "arguments": {
    "lx": 0.0,    // Left stick X-axis
    "ly": 1.0,    // Left stick Y-axis  
    "rx": 0.0,    // Right stick X-axis
    "ry": 0.0,    // Right stick Y-axis
    "keys": 514,  // Action key code
    "rate": 20,   // Movement rate
    "times": 1    // Duration multiplier
  }
}</tool_call>
```

## Usage in Training

These datasets can be used individually or combined:

- **Individual Training**: Train specific capabilities (movement, identity, actions)
- **Combined Training**: Use all datasets together for comprehensive robot training
- **Progressive Training**: Start with simple movement, add identity, then actions

## Configuration

The datasets are configured in `/home/tuannv/vlaa/vita/config/dataset_config.py`:

```python
GO2SimpleMovementDataset = {"chat_path": "/workspace/vita/datasets/go2/dataset.go2.simple-movement.json"}
GO2SelfIdentificationDataset = {"chat_path": "/workspace/vita/datasets/go2/dataset.go2.self-identification.json"}
GO2PredefinedActionDataset = {"chat_path": "/workspace/vita/datasets/go2/dataset.go2.predefined-action.json"}
```

Available dataset keys:
- `go2_simple_movement`: Basic movement training (132 entries)
- `go2_self_identification`: Identity and capability training (140 entries)
- `go2_predefined_action`: Special action training (36 entries)
- `go2_all`: Combined training (308 total entries from all three datasets)

## Usage in Training

To use these datasets in your training script, set the `dataset_use` parameter:

```python
# For individual dataset training
data_args = DataArguments(
    dataset_use="go2_simple_movement",  # or "go2_self_identification", "go2_predefined_action"
    system_prompt_path="/workspace/vita/datasets/go2/GO2_POLICY.txt",
)

# For combined training with all datasets
data_args = DataArguments(
    dataset_use="go2_all",
    system_prompt_path="/workspace/vita/datasets/go2/GO2_POLICY.txt",
)
```

## Testing and Validation

To test and validate the datasets:

```bash
cd /home/tuannv/vlaa/vita/datasets/go2

# Test dataset loading and configuration
python test_datasets.py

# Update and validate dataset files
python update_datasets.py
```

These scripts will:
- Verify JSON format and structure
- Check dataset configuration compatibility
- Validate conversation formats
- Ensure tool calls are properly formatted

## Regeneration

To rebuild the datasets, run:

```bash
cd /home/tuannv/vlaa/vita/datasets/go2
python build_go2_datasets.py
```

This will regenerate all three datasets with the latest content and variations.

## File Structure

```
/home/tuannv/vlaa/vita/datasets/go2/
├── dataset.go2.simple-movement.json      # 60 movement entries
├── dataset.go2.self-identification.json  # 20 identity entries  
├── dataset.go2.predefined-action.json    # 36 action entries
├── build_go2_datasets.py                 # Dataset generation script
├── update_datasets.py                    # Validation and update script
├── test_datasets.py                      # Testing script
└── README.md                             # This documentation
```
