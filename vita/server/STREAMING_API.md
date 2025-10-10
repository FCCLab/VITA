# VITA Server Streaming API

The VITA server now supports real-time streaming of text, audio, and image data from clients. This document describes the streaming API and usage patterns.

> **📋 For detailed message formats and data structures, see [MESSAGE_FORMATS.md](./MESSAGE_FORMATS.md)**

## Overview

The streaming API allows clients to send data in chunks over WebSocket connections, enabling real-time processing of large or continuous data streams. The server buffers incoming data and processes it when streams are complete.

## Socket Events

### Client → Server Events

#### `text_stream`
Stream text data in chunks.

**Payload:**
```json
{
  "text": "chunk of text"
}
```

**Parameters:**
- `text` (string): Text chunk to add to the stream

#### `audio_stream`
Stream audio data in chunks.

**Payload:**
```json
{
  "audio": [0, 1, 2, ...],  // Audio samples as array
  "sample_rate": 16000
}
```

**Parameters:**
- `audio` (array): Audio samples as a list of numbers
- `sample_rate` (integer): Sample rate in Hz (default: 16000)

#### `image_stream`
Stream image data in chunks.

**Payload:**
```json
{
  "image": "base64_encoded_image_data",
  "format": "base64"
}
```

**Parameters:**
- `image` (string): Image data (base64, URL, or binary)
- `format` (string): Format of image data ("base64", "url", "binary")


### Server → Client Events

#### Input Streaming Acknowledgments

##### `text_stream_received`
Acknowledgment that a text chunk was received.

**Payload:**
```json
{
  "status": "buffered",
  "session_id": "session_123"
}
```

##### `text_stream` (completion signal)
Text stream completion signal.

**Payload:**
```json
{
  "text": null,
  "session_id": "session_123"
}
```

##### `audio_stream_received`
Acknowledgment that an audio chunk was received.

**Payload:**
```json
{
  "status": "buffered",
  "session_id": "session_123"
}
```

##### `audio_stream` (completion signal)
Audio stream completion signal.

**Payload:**
```json
{
  "audio": null,
  "session_id": "session_123",
  "sample_rate": 16000
}
```

##### `image_stream_received`
Acknowledgment that an image chunk was received.

**Payload:**
```json
{
  "status": "buffered",
  "session_id": "session_123"
}
```

##### `image_stream` (completion signal)
Image stream completion signal.

**Payload:**
```json
{
  "image": null,
  "session_id": "session_123"
}
```

#### Output Streaming Events (Server → Client)

##### `text_response_stream`
Streaming text response chunk from server.

**Payload:**
```json
{
  "text": "chunk of response text",
  "session_id": "session_123"
}
```

##### `text_response_stream` (completion signal)
Text response completion signal from server.

**Payload:**
```json
{
  "text": null,
  "session_id": "session_123"
}
```

##### `audio_response_stream`
Streaming audio response chunk from server.

**Payload:**
```json
{
  "audio": [0, 1, 2, ...],
  "session_id": "session_123",
  "sample_rate": 24000
}
```

##### `audio_response_stream` (completion signal)
Audio response completion signal from server.

**Payload:**
```json
{
  "audio": null,
  "session_id": "session_123",
  "sample_rate": 24000
}
```

##### `image_response_stream`
Streaming image response chunk from server.

**Payload:**
```json
{
  "image": "base64_encoded_image_data",
  "session_id": "session_123"
}
```

##### `image_response_stream` (completion signal)
Image response completion signal from server.

**Payload:**
```json
{
  "image": null,
  "session_id": "session_123"
}
```

#### Traditional Response Events

##### `text_response`
Complete text response (non-streaming).

**Payload:**
```json
{
  "text": "complete response text"
}
```

##### `audio_response`
Audio response chunk (non-streaming).

**Payload:**
```json
{
  "audio_chunk": [0, 1, 2, ...],
  "session_id": "session_123",
  "sample_rate": 24000,
  "timestamp": 1234567890
}
```

##### `image_response`
Complete image response (non-streaming).

**Payload:**
```json
{
  "image": "base64_encoded_image_data",
  "session_id": "session_123"
}
```

## HTTP Endpoints

### `GET /streaming_status`
Get current streaming status for all sessions.

**Response:**
```json
{
  "active_text_streams": 2,
  "active_audio_streams": 1,
  "active_image_streams": 0,
  "active_audio_sessions": 3,
  "sessions": {
    "text_streams": ["session_1", "session_2"],
    "audio_streams": ["session_1"],
    "image_streams": [],
    "audio_sessions": ["session_1", "session_2", "session_3"]
  }
}
```

## Usage Examples

### Text Streaming
```javascript
// Stream text in chunks
socket.emit('text_stream', {
  text: 'Hello, '
});

socket.emit('text_stream', {
  text: 'world!'
});
```

### Audio Streaming
```javascript
// Stream audio in chunks
const audioChunk = new Float32Array(1024); // 1024 samples
socket.emit('audio_stream', {
  audio: Array.from(audioChunk),
  sample_rate: 16000
});

// Final chunk
socket.emit('audio_stream', {
  audio: Array.from(finalAudioChunk),
  sample_rate: 16000
});
```

### Image Streaming
```javascript
// Stream image data
socket.emit('image_stream', {
  image: base64ImageData,
  format: 'base64'
});
```

### Multimodal Streaming
```javascript
// Stream multiple data types
socket.emit('text_stream', { text: 'Hello' });
socket.emit('audio_stream', { audio: audioData });
socket.emit('image_stream', { image: imageData });

// Each stream sends None when complete
// No separate stream_complete event needed
```

### Output Streaming (Server → Client)
```javascript
// Listen for streaming text responses
socket.on('text_response_stream', (data) => {
  console.log('Text chunk:', data.text);
});

// Text completion is signaled by text: null
socket.on('text_response_stream', (data) => {
  if (data.text === null) {
    console.log('Text stream complete');
  } else {
    console.log('Text chunk:', data.text);
  }
});

// Listen for streaming audio responses
socket.on('audio_response_stream', (data) => {
  console.log('Audio chunk:', data.audio_chunk.length, 'samples');
});

// Audio completion is signaled by audio: null
socket.on('audio_response_stream', (data) => {
  if (data.audio === null) {
    console.log('Audio stream complete');
  } else {
    console.log('Audio chunk:', data.audio.length, 'samples');
  }
});

// Listen for streaming image responses
socket.on('image_response_stream', (data) => {
  console.log('Image chunk:', data.image.length, 'chars');
});

// Image completion is signaled by image: null
socket.on('image_response_stream', (data) => {
  if (data.image === null) {
    console.log('Image stream complete');
  } else {
    console.log('Image chunk:', data.image.length, 'chars');
  }
});
```

### Bidirectional Streaming
```javascript
// Send streaming input
socket.emit('text_stream', { text: 'Generate a response' });

// Receive streaming output
socket.on('text_response_stream', (data) => {
  // Process streaming response as it arrives
  displayTextChunk(data.text);
});

// Handle text completion
socket.on('text_response_stream', (data) => {
  if (data.text === null) {
    // Finalize response display
    finalizeTextResponse();
  } else {
    displayTextChunk(data.text);
  }
});
```

## Implementation Details

### Buffering
- Each session maintains separate buffers for text, audio, and image streams
- Buffers are automatically cleaned up on disconnect
- Data is accumulated until individual stream completion signals are received

### Processing
- Individual streams are processed when marked complete
- Multimodal data is processed when individual streams are completed
- All buffered data is combined and sent to the model

### Error Handling
- Invalid data formats are rejected with error events
- Buffer cleanup prevents memory leaks
- Graceful handling of disconnections

### Performance
- Streaming reduces memory usage for large files
- Real-time processing enables low-latency applications
- Efficient buffering minimizes processing overhead

## Client Libraries

### Python
```python
import socketio

sio = socketio.Client()

@sio.event
def text_stream_complete(data):
    print(f"Text complete: {data}")

sio.connect('http://localhost:8081')
sio.emit('text_stream', {'text': 'Hello'})
```

### JavaScript
```javascript
const socket = io('http://localhost:8081');

socket.on('text_stream_complete', (data) => {
  console.log('Text complete:', data);
});

socket.emit('text_stream', {
  text: 'Hello'
});
```

## Testing

Use the provided test clients:
- `test_streaming_client.py`: Full SocketIO client with all streaming features
- `test_streaming_simple.py`: Simple data structure and workflow tests

## Migration from Non-Streaming API

The streaming API is additive and doesn't break existing functionality:

- `multimodal` event: Still supported for complete data
- `audio` event: Still supported for complete audio
- New streaming events: Provide real-time capabilities

Clients can use either approach or combine them as needed.
