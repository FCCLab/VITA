# GO 2 Robot Training Datasets

This directory contains five specialized datasets for training the GO 2 quadruped robot with different capabilities.

## Dataset Overview

### 1. Simple Movement Dataset (`dataset.go2.simple-movement.json`)
- **Purpose**: Parameterized robot movement commands with calculated rate and duration
- **Entries**: 180 training examples (90 original + 90 with command variety)
- **Content**: Forward, backward, left, right, turn movements with specific distances, durations, and degrees
- **Tool Calls**: All entries include movement tool calls with calculated rate and duration based on movement parameters
- **Command Variety**: Includes polite, impolite, and alternative expressions for natural language diversity
- **Movement Types**: 
  - **Linear Movements**: `moveforward`, `movebackward`, `totheleft`, `totheright` (0.5, 1.0, 2.0, 3.0, 5.0 meters)
  - **Rotational Movements**: `turnleft`, `turnright` (30, 45, 90, 180, 270 degrees)
- **Command Styles**:
  - **Polite**: "Could you please move forward for 2 meters?", "Would you mind turning right 90 degrees?"
  - **Impolite**: "Move forward 2 meters.", "Turn right 90 degrees."
  - **Alternative**: "I need you to move forward 2 meters.", "Go ahead and turn right 90 degrees."
- **Technical Features**:
  - **Speed Calculations**: Forward/backward 2.0 m/s, lateral 0.5 m/s, rotation 20°/s
  - **Timing Calculations**: Automatic duration and rate calculations
  - **Thinking Process**: AI reasoning with `<thinking>` tags showing decision-making
  - **Wait Patterns**: `<wait>X<wait>\nI have [completed action]`

### 2. Self-Identification Dataset (`dataset.go2.self-identification.json`)
- **Purpose**: Robot identity and comprehensive self-description
- **Entries**: 140 training examples
- **Content**: Questions about robot identity, capabilities, technical specifications, and Unitree GO 2 EDU information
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

### 4. Negative Actions Dataset (`dataset.go2.negative-actions.json`)
- **Purpose**: Commands that the robot cannot understand or execute
- **Entries**: 77 training examples
- **Content**: 
  - **Physical Impossibilities**: Fly, swim, climb walls, walk on ceiling, move through walls
  - **Unsupported Actions**: Cook, drive car, write letters, pick up objects, open doors
  - **Invalid Commands**: Extreme movements, invalid parameters, impossible combinations
  - **Dangerous/Unsafe Actions**: Jump off buildings, walk into traffic, destroy property
  - **Technical Limitations**: Access internet, hack systems, control other robots
  - **Biological Impossibilities**: Feel emotions, eat food, breathe, reproduce, age
- **Tool Calls**: No tool calls (refusal responses only)
- **Sample Commands**:
  - "Can you fly?"
  - "Cook me dinner"
  - "Jump 10 meters high"
  - "Attack someone"
  - "Feel emotions"
  - "Pause"

### 5. Casual Conversation Dataset (`dataset.go2.casual-conversation.json`)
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
    "duration": 1    // Duration in seconds
  }
}</tool_call>
```

## Recent Updates

### Simple Movement Dataset Enhancements (Latest)
- **Command Variety**: Added 90 new entries with polite, impolite, and alternative command expressions
- **Natural Language Diversity**: Multiple ways to express the same movement command
- **Thinking Process**: Enhanced AI reasoning with detailed `<thinking>` tags
- **Clean Formatting**: Removed unnecessary words ("now", "please", "...") from thinking content
- **Proper Punctuation**: Fixed spacing and punctuation issues for better readability

### Dataset Statistics
- **Total Entries**: 599 across all five datasets
- **Simple Movement**: 180 entries (doubled with command variety)
- **Self-Identification**: 140 entries
- **Predefined Actions**: 152 entries  
- **Negative Actions**: 77 entries
- **Casual Conversation**: 50 entries

## Usage in Training

These datasets can be used individually or combined:

- **Individual Training**: Train specific capabilities (movement, identity, actions)
- **Combined Training**: Use all datasets together for comprehensive robot training
- **Progressive Training**: Start with simple movement, add identity, then actions
- **Command Variety Training**: Use the enhanced simple movement dataset for natural language understanding

## Configuration

The datasets are configured in `/home/tuannv/vlaa/vita/config/dataset_config.py`:

```python
GO 2SimpleMovementDataset = {"chat_path": "/workspace/vita/datasets/go2/dataset.go2.simple-movement.json"}
GO 2SelfIdentificationDataset = {"chat_path": "/workspace/vita/datasets/go2/dataset.go2.self-identification.json"}
GO 2PredefinedActionDataset = {"chat_path": "/workspace/vita/datasets/go2/dataset.go2.predefined-action.json"}
```

Available dataset keys:
- `go2_simple_movement`: Basic movement training (180 entries)
- `go2_self_identification`: Identity and capability training (140 entries)
- `go2_predefined_action`: Special action training (152 entries)
- `go2_negative_actions`: Negative action training (77 entries)
- `go2_casual_conversation`: Casual conversation training (50 entries)
- `go2_all`: Combined training (599 total entries from all five datasets)

## Usage in Training

To use these datasets in your training script, set the `dataset_use` parameter:

```python
# For individual dataset training
data_args = DataArguments(
    dataset_use="go2_simple_movement",  # or "go2_self_identification", "go2_predefined_action"
    system_prompt_path="/workspace/vita/datasets/go2/GO 2_POLICY.txt",
)

# For combined training with all datasets
data_args = DataArguments(
    dataset_use="go2_all",
    system_prompt_path="/workspace/vita/datasets/go2/GO 2_POLICY.txt",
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

This will regenerate all five datasets with the latest content and variations.

## File Structure

```
/home/tuannv/vlaa/vita/datasets/go2/
├── dataset.go2.simple-movement.json      # 180 movement entries (with command variety)
├── dataset.go2.self-identification.json  # 140 identity entries  
├── dataset.go2.predefined-action.json    # 152 action entries
├── dataset.go2.negative-actions.json     # 77 negative action entries
├── dataset.go2.casual-conversation.json  # 50 casual conversation entries
├── build_go2_datasets.py                 # Dataset generation script
├── update_datasets.py                    # Validation and update script
├── test_datasets.py                      # Testing script
└── README.md                             # This documentation
```
