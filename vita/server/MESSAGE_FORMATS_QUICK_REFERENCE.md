# VITA Message Formats - Quick Reference

## Client → Server Events

| Event | Purpose | Key Fields |
|-------|---------|------------|
| `text_stream` | Stream text input | `text`, `complete` |
| `audio_stream` | Stream audio input | `audio[]`, `sample_rate`, `complete` |
| `image_stream` | Stream image input | `image`, `format`, `complete` |
| `stream_complete` | Signal completion | `type` |

## Server → Client Events

| Event | Purpose | Key Fields |
|-------|---------|------------|
| `text_response` | Complete text response | `text`, `session_id` |
| `text_response_stream` | Streaming text chunk | `text`, `session_id` (text=null for completion) |
| `audio_response` | Complete audio response | `audio[]`, `session_id`, `sample_rate` |
| `audio_response_stream` | Streaming audio chunk | `audio[]`, `session_id`, `sample_rate` (audio=null for completion) |
| `image_response` | Complete image response | `image`, `session_id` |
| `image_response_stream` | Streaming image chunk | `image`, `session_id` (image=null for completion) |
| `tool_result` | Tool execution result | `tool_name`, `result`, `session_id` |
| `tool_error` | Tool execution error | `tool_name`, `error`, `session_id` |

## Server → Model Messages

| Type | Purpose | Key Fields |
|------|---------|------------|
| `multimodal` | Combined input request | `type`, `session_id`, `text`, `images[]`, `audio`, `sample_rate`, `timestamp` |
| `text` | Text-only request (legacy) | `type`, `session_id`, `text`, `timestamp` |
| `audio` | Audio-only request (legacy) | `type`, `session_id`, `audio`, `sample_rate`, `timestamp` |
| `image` | Image-only request (legacy) | `type`, `session_id`, `images[]`, `timestamp` |

## Model → Server Messages

| Type | Purpose | Key Fields |
|------|---------|------------|
| `text` | Text response | `type`, `session_id`, `text`, `streaming`, `complete`, `timestamp` |
| `audio` | Audio response | `type`, `session_id`, `audio_data{audio_chunk, sample_rate}`, `streaming`, `complete`, `timestamp` |
| `image` | Image response | `type`, `session_id`, `image_data`, `streaming`, `complete`, `timestamp` |
| `tool_result` | Tool result | `type`, `session_id`, `tool_name`, `result`, `timestamp` |
| `tool_error` | Tool error | `type`, `session_id`, `tool_name`, `error`, `timestamp` |

## Data Types

| Field | Type | Description |
|-------|------|-------------|
| `text` | String/null | UTF-8 encoded text (null for completion) |
| `audio` | Array<Float>/null | Audio samples (-1.0 to 1.0) (null for completion) |
| `image` | String/null | Base64 encoded image data (null for completion) |
| `session_id` | String | Unique session identifier |
| `timestamp` | Float | Unix timestamp with microseconds |

## Common Patterns

### Text Input → Text + Audio Output
```javascript
// Client sends text
socket.emit('text_stream', {text: "Hello"});

// Server receives text + audio responses
socket.on('text_response_stream', (data) => { /* handle text */ });
socket.on('audio_response_stream', (data) => { /* handle audio */ });
```

### Audio Input → Text + Audio Output
```javascript
// Client sends audio
socket.emit('audio_stream', {audio: [...], sample_rate: 16000});

// Server receives text + audio responses
socket.on('text_response_stream', (data) => { /* handle text */ });
socket.on('audio_response_stream', (data) => { /* handle audio */ });
```

### Multimodal Input → Multimodal Output
```javascript
// Client sends audio + image
socket.emit('audio_stream', {audio: [...], sample_rate: 16000});
socket.emit('image_stream', {image: "data:image/...", format: "base64"});

// Server receives text + audio responses
socket.on('text_response_stream', (data) => { /* handle text */ });
socket.on('audio_response_stream', (data) => { /* handle audio */ });
```

## Error Handling

| Event | Purpose | Key Fields |
|-------|---------|------------|
| `error` | General error | `message`, `session_id` |
| `connect_error` | Connection error | Error object |
| `disconnect` | Connection lost | Reason string |

## File Saving Format

All output files are saved to `logs/asset/` (or `asset/` as fallback) with format:
```
timestamp_<type>_sessionid.ext
```

Examples:
- `20251010_043743_text_session123.txt`
- `20251010_043743_audio_session123.wav`
- `20251010_043743_image_session123_1.png`

## Quick Tips

1. **Streaming**: All responses are streaming by default
2. **Completion**: Check for `null` values in data fields (text=null, audio=null, image=null)
3. **Session ID**: Always include for tracking
4. **Audio Format**: Input 16kHz, Output 24kHz
5. **Image Format**: Base64 encoded data URLs
6. **Error Handling**: Always listen for `error` events
7. **Cleanup**: Sessions auto-cleanup on disconnect
