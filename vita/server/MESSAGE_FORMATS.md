# VITA Server Message Formats

This document describes the message formats used for communication between:
- **Client ↔ Server** (Socket.IO events)
- **Server ↔ Model** (Queue-based communication)

## Table of Contents
1. [Client ↔ Server Communication](#client--server-communication)
2. [Server ↔ Model Communication](#server--model-communication)
3. [Message Flow Examples](#message-flow-examples)

## Important: Completion Detection

**Completion is detected differently for input and output streams:**

### Input Streams (Client → Server)
- **Client sends**: `{"text": null}`, `{"audio": null}`, `{"image": null}` to signal completion
- **Server action**: Processes accumulated data, sends to model
- **Server does NOT send**: Acknowledgment or completion signal back

### Output Streams (Server → Client)  
- **Server behavior**: Stops sending data when complete
- **Client detects**: Completion via **inactivity timeout** (e.g., 10 seconds with no data)
- **Server does NOT send**: `None` or completion signals

### Model → Server (Internal)
- **Model sends**: `{"text_data": None}`, `{"audio_data": None}`, `{"image_data": None}` for internal completion tracking
- **Server uses**: These signals to save files and clean up buffers
- **NOT forwarded to client**: Client uses timeout instead

**Key Points:**
- ✅ **Input**: Client explicitly signals completion with `null`
- ✅ **Output**: Client detects completion via inactivity timeout
- ✅ **Simple**: No bidirectional completion handshake needed
- ✅ **Robust**: Works even with packet loss or network issues

See [COMPLETION_DETECTION.md](COMPLETION_DETECTION.md) for detailed implementation guide.

---

## Client ↔ Server Communication

### Input Streaming Events (Client → Server)

#### 1. Text Stream
```javascript
// Event: text_stream
{
  "text": "Hello, how are you?"
}
```

#### 2. Audio Stream
```javascript
// Event: audio_stream
{
  "audio": [0.1, -0.2, 0.3, ...],  // Array of audio samples
  "sample_rate": 16000
}
```

#### 3. Image Stream
```javascript
// Event: image_stream
{
  "image": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAA...",  // Base64 encoded image
  "format": "base64"  // "base64", "url", or "binary"
}
```


### Output Response Events (Server → Client)

#### 1. Text Response (Complete)
```javascript
// Event: text_response
{
  "text": "I'm doing well, thank you for asking!",
  "session_id": "session_123"
}
```

#### 2. Text Response (Streaming)
```javascript
// Event: text_response_stream
{
  "text": "I'm doing well, ",
  "session_id": "session_123"
}

// Event: text_response_stream (completion signal)
{
  "text": null,
  "session_id": "session_123"
}
```

#### 3. Audio Response (Complete)
```javascript
// Event: audio_response
{
  "audio": [0.1, -0.2, 0.3, ...],  // Array of audio samples
  "session_id": "session_123",
  "sample_rate": 24000
}
```

#### 4. Audio Response (Streaming)
```javascript
// Event: audio_response_stream
{
  "audio": [0.1, -0.2, 0.3, ...],  // Array of audio samples
  "session_id": "session_123",
  "sample_rate": 24000
}

// Event: audio_response_stream (completion signal)
{
  "audio": null,
  "session_id": "session_123",
  "sample_rate": 24000
}
```

#### 5. Image Response (Complete)
```javascript
// Event: image_response
{
  "image": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAA...",
  "session_id": "session_123"
}
```

#### 6. Image Response (Streaming)
```javascript
// Event: image_response_stream
{
  "image": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAA...",
  "session_id": "session_123"
}

// Event: image_response_stream (completion signal)
{
  "image": null,
  "session_id": "session_123"
}
```

#### 7. Tool Results
```javascript
// Event: tool_result
{
  "tool_name": "calculator",
  "result": "42",
  "session_id": "session_123"
}

// Event: tool_error
{
  "tool_name": "calculator",
  "error": "Division by zero",
  "session_id": "session_123"
}
```

#### 8. Stream Acknowledgments
```javascript
// Event: text_stream_received
{
  "status": "buffered",
  "session_id": "session_123"
}

// Event: text_stream (completion signal)
{
  "text": null,
  "session_id": "session_123"
}

// Event: audio_stream_received
{
  "status": "buffered",
  "session_id": "session_123"
}

// Event: audio_stream (completion signal)
{
  "audio": null,
  "session_id": "session_123",
  "sample_rate": 16000
}

// Event: image_stream_received
{
  "status": "buffered",
  "session_id": "session_123"
}

// Event: image_stream (completion signal)
{
  "image": null,
  "session_id": "session_123"
}
```

#### 9. Error Events
```javascript
// Event: error
{
  "message": "Invalid audio format",
  "session_id": "session_123"
}
```

---

## Server ↔ Model Communication

### Input Messages (Server → Model)

#### 1. Multimodal Request
```python
# Message type: "multimodal"
{
    "type": "multimodal",
    "session_id": "session_123",
    "text": "Hello, how are you?",  # Can be None
    "images": [                     # Can be None or empty list
        "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAA...",
        "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQEAYABgAAD..."
    ],
    "audio": b'\x00\x01\x02\x03...',  # Can be None (bytes)
    "sample_rate": 16000,           # Can be None
    "timestamp": 1697123456.789
}
```

#### 2. Text-Only Request
```python
# Message type: "text" (legacy, now converted to multimodal)
{
    "type": "text",
    "session_id": "session_123",
    "text": "Hello, how are you?",
    "timestamp": 1697123456.789
}
```

#### 3. Audio-Only Request
```python
# Message type: "audio" (legacy, now converted to multimodal)
{
    "type": "audio",
    "session_id": "session_123",
    "audio": b'\x00\x01\x02\x03...',
    "sample_rate": 16000,
    "timestamp": 1697123456.789
}
```

#### 4. Image-Only Request
```python
# Message type: "image" (legacy, now converted to multimodal)
{
    "type": "image",
    "session_id": "session_123",
    "images": [
        "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAA..."
    ],
    "timestamp": 1697123456.789
}
```

### Output Messages (Model → Server)

#### 1. Text Response (Complete)
```python
# Message type: "text"
{
    "type": "text",
    "session_id": "session_123",
    "text": "I'm doing well, thank you for asking!",
    "timestamp": 1697123456.789
}
```

#### 2. Text Response (Streaming)
```python
# Message type: "text"
{
    "type": "text",
    "session_id": "session_123",
    "text_data": "I'm doing well, ",
    "timestamp": 1697123456.789
}

# Final chunk
{
    "type": "text",
    "session_id": "session_123",
    "text_data": None,  # None indicates completion
    "timestamp": 1697123456.789
}
```

#### 3. Audio Response (Complete)
```python
# Message type: "audio"
{
    "type": "audio",
    "session_id": "session_123",
    "audio_data": {
        "audio_chunk": [0.1, -0.2, 0.3, ...],  # Array of audio samples
        "sample_rate": 24000,
        "timestamp": 1697123456.789
    }
}
```

#### 4. Audio Response (Streaming)
```python
# Message type: "audio"
{
    "type": "audio",
    "session_id": "session_123",
    "audio_data": {
        "audio_chunk": [0.1, -0.2, 0.3, ...],  # Array of audio samples
        "sample_rate": 24000,
        "timestamp": 1697123456.789
    }
}

# Final chunk (completion signal)
{
    "type": "audio",
    "session_id": "session_123",
    "audio_data": None  # None indicates completion
}
```

#### 5. Image Response (Complete)
```python
# Message type: "image"
{
    "type": "image",
    "session_id": "session_123",
    "image_data": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAA..."
}
```

#### 6. Image Response (Streaming)
```python
# Message type: "image"
{
    "type": "image",
    "session_id": "session_123",
    "image_data": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAA..."
}

# Final chunk (completion signal)
{
    "type": "image",
    "session_id": "session_123",
    "image_data": None  # None indicates completion
}
```

#### 7. Tool Results
```python
# Message type: "tool_result"
{
    "type": "tool_result",
    "session_id": "session_123",
    "tool_name": "calculator",
    "result": "42",
    "timestamp": 1697123456.789
}

# Message type: "tool_error"
{
    "type": "tool_error",
    "session_id": "session_123",
    "tool_name": "calculator",
    "error": "Division by zero",
    "timestamp": 1697123456.789
}
```

---

## Message Flow Examples

### Example 1: Text Input → Text + Audio Output

#### Client → Server
```javascript
// 1. Send text stream
socket.emit('text_stream', {
  "text": "Who are you?"
});
```

#### Server → Model
```python
# 2. Convert to multimodal request
{
    "type": "multimodal",
    "session_id": "session_123",
    "text": "Who are you?",
    "images": None,
    "audio": None,
    "sample_rate": None,
    "timestamp": 1697123456.789
}
```

#### Model → Server
```python
# 3a. Text response (streaming)
{
    "type": "text",
    "session_id": "session_123",
    "text": "I am VITA, ",
    "timestamp": 1697123456.789
}

# 3b. Text response (complete)
{
    "type": "text",
    "session_id": "session_123",
    "text": None,  # None indicates completion
    "timestamp": 1697123456.789
}

# 3c. Audio response (streaming)
{
    "type": "audio",
    "session_id": "session_123",
    "audio_data": {
        "audio_chunk": [0.1, -0.2, 0.3, ...],
        "sample_rate": 24000
    },
    "timestamp": 1697123456.789
}

# 3d. Audio response (complete)
{
    "type": "audio",
    "session_id": "session_123",
    "audio_data": None,  # None indicates completion
    "timestamp": 1697123456.789
}
```

#### Server → Client
```javascript
// 4a. Text stream to client
socket.emit('text_response_stream', {
  "text": "I am VITA, ",
  "session_id": "session_123"
});

// 4b. Text completion signal
socket.emit('text_response_stream', {
  "text": null,
  "session_id": "session_123"
});

// 4c. Audio stream to client
socket.emit('audio_response_stream', {
  "audio": [0.1, -0.2, 0.3, ...],
  "session_id": "session_123",
  "sample_rate": 24000
});

// 4d. Audio completion signal
socket.emit('audio_response_stream', {
  "audio": null,
  "session_id": "session_123",
  "sample_rate": 24000
});
```

### Example 2: Audio + Image Input → Text + Audio Output

#### Client → Server
```javascript
// 1. Send audio stream
socket.emit('audio_stream', {
  "audio": [0.1, -0.2, 0.3, ...],
  "sample_rate": 16000
});

// 2. Send image stream
socket.emit('image_stream', {
  "image": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAA...",
  "format": "base64"
});
```

#### Server → Model
```python
# 3. Combine into multimodal request
{
    "type": "multimodal",
    "session_id": "session_123",
    "text": None,
    "images": ["data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAA..."],
    "audio": b'\x00\x01\x02\x03...',
    "sample_rate": 16000,
    "timestamp": 1697123456.789
}
```

#### Model → Server → Client
```python
# 4. Model processes and returns text + audio responses
# (Same format as Example 1, steps 3-4)
```

---

## Data Types and Constraints

### Audio Data
- **Format**: Array of floating-point numbers (typically -1.0 to 1.0)
- **Sample Rates**: 
  - Input: 16000 Hz (common for speech recognition)
  - Output: 24000 Hz (common for TTS)
- **Chunking**: Audio is streamed in chunks for real-time processing

### Image Data
- **Format**: Base64-encoded strings
- **Supported Formats**: PNG, JPEG, GIF, WebP
- **Data URL Format**: `data:image/<format>;base64,<base64_data>`
- **Size Limits**: Recommended max 10MB per image

### Text Data
- **Format**: UTF-8 encoded strings
- **Encoding**: All text is UTF-8 encoded
- **Length Limits**: No hard limits, but very long texts may impact performance

### Session IDs
- **Format**: String identifiers
- **Generation**: Auto-generated by Socket.IO (request.sid)
- **Uniqueness**: Guaranteed unique per connection
- **Persistence**: Valid for the duration of the connection

### Timestamps
- **Format**: Unix timestamp (seconds since epoch)
- **Precision**: Floating-point (includes microseconds)
- **Timezone**: UTC
- **Example**: `1697123456.789`

---

## Error Handling

### Client → Server Errors
```javascript
// Connection errors
socket.on('connect_error', (error) => {
  console.error('Connection failed:', error);
});

// Server errors
socket.on('error', (data) => {
  console.error('Server error:', data.message);
});
```

### Server → Model Errors
```python
# Model processing errors
{
    "type": "error",
    "session_id": "session_123",
    "error": "Model processing failed",
    "timestamp": 1697123456.789
}
```

### Common Error Scenarios
1. **Invalid audio format**: Unsupported sample rate or encoding
2. **Image too large**: Exceeds size limits
3. **Model timeout**: Processing takes too long
4. **Connection lost**: Network or server issues
5. **Invalid session**: Session ID not found

---

## Performance Considerations

### Streaming Benefits
- **Lower latency**: Responses start immediately
- **Better UX**: Users see progress in real-time
- **Memory efficient**: No need to buffer entire responses
- **Scalable**: Can handle multiple concurrent streams

### Optimization Tips
1. **Chunk sizes**: Balance between latency and overhead
2. **Buffer management**: Clean up completed sessions
3. **Error recovery**: Handle partial failures gracefully
4. **Rate limiting**: Prevent overwhelming the model

---

## Security Considerations

### Input Validation
- **Audio**: Validate sample rates and data formats
- **Images**: Check file sizes and formats
- **Text**: Sanitize input to prevent injection attacks

### Session Management
- **Isolation**: Each session is isolated from others
- **Cleanup**: Sessions are cleaned up on disconnect
- **Timeouts**: Long-running sessions are automatically terminated

### Data Privacy
- **Temporary storage**: Data is only stored during processing
- **File cleanup**: Generated files are cleaned up after use
- **Logging**: Sensitive data is not logged in plain text
