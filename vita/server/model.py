"""
Model manager for VITA server.
Runs as a separate process and communicates with listener via queues.
"""

from __future__ import annotations

import os
import time
import sys
import json
import glob
import torch
import re
import numpy as np
from typing import Optional
from queue import Empty
from datetime import datetime
from transformers import TextStreamer
from enum import Enum

# Ensure the VITA repo is on PYTHONPATH
sys.path.insert(0, "/workspace/3thrdparties/VITA")

from vita.model.builder import load_pretrained_model
from vita.util.mm_utils import get_model_name_from_path, tokenizer_image_audio_token
from vita.conversation import conv_templates, SeparatorStyle
from vita.constants import IMAGE_TOKEN_INDEX, AUDIO_TOKEN_INDEX

# Import common logger and other systems
from logger import get_logger

# Import StreamingTTS and Tool system
from tts import StreamingTTS
from tool import get_tool_by_name

class TextMode(Enum):
    """Enum for tool call mode."""
    TOOL_CALL = "tool_call"
    SENTENCE = "sentence"


class VITATextStreamer(TextStreamer):
    """Custom TextStreamer that streams text and audio directly to output queues."""
    
    def __init__(self, tokenizer, text_queue, audio_queue, tool_queue, session_id=None, skip_prompt=False, skip_special_tokens=False, log_dir=None, debug=False):
        super().__init__(tokenizer, skip_prompt=skip_prompt, skip_special_tokens=skip_special_tokens)
        self.accumulated_text = ""
        self.sentence_buffer = ""  # Buffer for accumulating sentences
        self.tool_call_buffer = ""  # Buffer for accumulating tool calls
        self.session_id = session_id
        self.logger = get_logger('streamer')
        self.text_queue = text_queue
        self.audio_queue = audio_queue
        self.tool_queue = tool_queue
        
        # Create and initialize StreamingTTS with external audio output queue
        self.tts_manager = StreamingTTS(
            audio_output_queue=self.audio_queue,
            session_id=self.session_id
        )
        if self.tts_manager.is_model_loaded():
            self.tts_manager.start_streaming()
            self.logger.info("✅ StreamingTTS initialized and started")
        else:
            self.logger.warning("⚠️ StreamingTTS failed to load")
            self.tts_manager = None
        
        print(f"\n🎤 Streaming:")

        self.text_mode = TextMode.SENTENCE
        self.tool_call_mode_start = "<tool_call>"
        self.tool_call_mode_end = "</tool_call>"
    
    def put(self, value):
        """Override put method to stream text and send words to TTS."""
        # value is a tensor, so we need to decode it first
        if value is None or value.numel() == 0:  # Check if tensor has values
            return
        
        # Handle both 1D and 2D tensors (squeeze to 1D if needed)
        if value.dim() > 1:
            value = value.squeeze(0)  # Remove batch dimension if present
        
        # Decode the tensor to text
        decoded_text = self.tokenizer.decode(value, skip_special_tokens=True)
        if not decoded_text.strip():  # Only add non-empty text
            return
        
        self.accumulated_text += decoded_text
        print(decoded_text, end='', flush=True)  # Stream directly to stdout
        
        if self.accumulated_text[-len(self.tool_call_mode_start):] == self.tool_call_mode_start:
            self.tool_call_buffer = ""
            self.text_mode = TextMode.TOOL_CALL
            return
        elif self.accumulated_text[-len(self.tool_call_mode_end):] == self.tool_call_mode_end:
            self.logger.info(f"******** Tool call buffer:\n=====\n{self.tool_call_buffer}\n======")
            self._process_tool_call(self.tool_call_buffer)
            self.text_mode = TextMode.SENTENCE
            return

        if self.text_mode == TextMode.SENTENCE:
            if self.session_id:
                # Stream text to text output queue
                text_response = {
                    "type": "text",
                    "session_id": self.session_id,
                    "text_data": decoded_text
                }
                self.text_queue.put(text_response)

            # Send complete sentences to TTS if available
            if self.tts_manager and self.tts_manager.is_model_loaded() and self.session_id:
                self.sentence_buffer += decoded_text
                sentences = self._extract_sentences(self.sentence_buffer)
                if not sentences:
                    return

                # self.logger.info(f"📝 Extracted {len(sentences)} complete sentences from buffer")
                for sentence in sentences:
                    # Remove all instances of "</s>" from the sentence and keep allowed characters only
                    sentence = sentence.replace("</s>", "")
                    sentence = ''.join(c for c in sentence if c.isalnum() or c in ".!? ',;()")
                    if len(sentence) == 0:
                        continue

                    self.tts_manager.add_text(sentence, self.session_id)
                    self.logger.info(f" [TTS: {sentence[:20]}...]")
                    # self.logger.info(f"🎤 Sent sentence to TTS: '{sentence[:50]}...'")
        elif self.text_mode == TextMode.TOOL_CALL:
            self.tool_call_buffer += decoded_text
        
    def end(self):
        """Override end method to signal completion."""

        # Process any remaining text in sentence buffer
        if self.sentence_buffer.strip() and self.tts_manager and self.tts_manager.is_model_loaded() and self.session_id:
            remaining_text = self.sentence_buffer.strip()
            # Clean up the remaining text
            remaining_text = remaining_text.replace("</s>", "")
            remaining_text = ''.join(c for c in remaining_text if c.isalnum() or c in ".!? ',;()")
            if remaining_text:
                self.tts_manager.add_text(remaining_text, self.session_id)
            self.logger.info(f" [TTS: {remaining_text[:20]}...]")
            # self.logger.info(f"🎤 Sent remaining text to TTS: '{remaining_text[:50]}...'")
            self.sentence_buffer = ""

        # Text generation complete - server will detect via timeout
        # No completion signal sent to allow client-side timeout detection
        self.logger.info(f"📝 Text generation complete for session {self.session_id}")

        self.logger.info(f"\n✅ Accumulated text:\n=====\n{self.accumulated_text}\n======")
        return self.accumulated_text

    def get_audio_chunk(self, timeout: float = 0.1):
        """Get the next audio chunk from the StreamingTTS."""
        if self.tts_manager and self.tts_manager.is_model_loaded():
            return self.tts_manager.get_audio_chunk(timeout=timeout)
        return None
    
    def is_tts_loaded(self):
        """Check if TTS is loaded and ready."""
        return self.tts_manager is not None and self.tts_manager.is_model_loaded()
    
    def _extract_sentences(self, text):
        """Extract complete sentences from accumulated text."""
        import re
        # Improved pattern: match sentences ending with . ! ? followed by whitespace or end of string
        # Also handles cases where punctuation might be followed by quotes or other characters
        pattern = r'([^.!?]*[.!?](?:\s+|$))'
        sentences = re.findall(pattern, text)
        
        # Clean up sentences (remove extra whitespace)
        cleaned_sentences = []
        for sentence in sentences:
            cleaned = sentence.strip()
            if cleaned:  # Only add non-empty sentences
                cleaned_sentences.append(cleaned)
        
        # Update buffer to keep incomplete sentence
        if cleaned_sentences:
            # Find the position after the last complete sentence
            last_sentence = sentences[-1]
            idx = text.rfind(last_sentence) + len(last_sentence)
            self.sentence_buffer = text[idx:].strip()
            return cleaned_sentences
        return []

    def _process_tool_call(self, tool_call_buffer):
        """Process the tool call buffer and execute tool with queue access."""
        try:
            json_data = json.loads(tool_call_buffer)
        except Exception as e:
            self.logger.error(f"❌ Error parsing tool call JSON: {e}")
            return

        server = json_data.get("server")
        tool_name = json_data.get("name")
        args = json_data.get("arguments")

        try:
            tool = get_tool_by_name(tool_name)
        except Exception as e:
            self.logger.error(f"❌ Error getting tool '{tool_name}': {e}")
            return

        try:
            # Pass the tool queue to the tool so it can send commands
            result = tool.execute(
                server=server,
                session_id=self.session_id,
                tool_queue=self.tool_queue,
                **args
            )
            self.logger.info(f"✅ Tool '{tool_name}' executed successfully")
            
        except Exception as e:
            self.logger.error(f"❌ Error executing tool '{tool_name}': {e}")

class VITAModelManager:
    """Responsible for loading the model and serving inference utilities."""

    def __init__(self, model_path: str, input_queue, text_output_queue, audio_output_queue, tool_output_queue, stop_event, log_dir=None, debug=False):
        self._model_path = model_path
        self._loaded = False
        self.input_queue = input_queue  # Queue to receive processed data from listener
        self.text_output_queue = text_output_queue  # Queue to send text outputs back to listener
        self.audio_output_queue = audio_output_queue  # Queue to send audio chunks back to listener
        self.tool_output_queue = tool_output_queue  # Queue to send tool results back to listener
        self.stop_event = stop_event
        self.log_dir = log_dir or './logs'
        self.debug = debug
        self.logger = get_logger('model')
        
        # Model components
        self.tokenizer = None
        self.model = None
        self.image_processor = None
        self.audio_processor = None
        self.conv = None
        self.streamer = None
        
        self._load()

    def _load(self) -> None:
        """Load the VITA model checkpoint similar to the notebook."""
        if not os.path.exists(self._model_path):
            raise FileNotFoundError(f"Model path not found: {self._model_path}")
        
        self.logger.info("-" * 20)
        self.logger.info(f"🔍 Loading VITA model from: {self._model_path}")
        
        # Find latest checkpoint if model_path is a directory
        model_path = self._find_latest_checkpoint(self._model_path)
        self.logger.info(f"📁 Using checkpoint: {model_path}")
        
        # Get model name
        model_name = get_model_name_from_path(model_path)
        self.logger.info(f"🏷️ Model name: {model_name}")
        
        # Load tokenizer, model, and image processor
        self.logger.info("🔄 Loading tokenizer, model, and image processor...")
        self.tokenizer, self.model, self.image_processor, _ = load_pretrained_model(
            model_path=model_path,
            model_base=None,
            model_name=model_name,
            model_type="qwen2p5_instruct",
            device_map="auto",
            device="cuda"
        )
        
        # Set model to eval mode
        self.model.eval()
        self.logger.info("✅ Model set to eval mode")
        
        # Get audio processor from audio encoder
        audio_encoder = self.model.get_audio_encoder()
        audio_encoder.to(dtype=torch.float16)
        self.audio_processor = audio_encoder.audio_processor
        self.logger.info("✅ Audio processor initialized")
        
        # Initialize conversation template
        self.conv = conv_templates["mixtral_two"].copy()
        
        # Ensure system array has at least 3 elements
        while len(self.conv.system) < 3:
            self.conv.system.append("")
        
        self.conv.system[0] = ""
        self.conv.system[1] = ""
        self.conv.system[2] = ""
        self.logger.info("💬 Conversation template initialized")
        
        # Initialize VITA streamer
        self.logger.info("🎤 Initializing VITA Text Streamer...")
        self.streamer = VITATextStreamer(
            tokenizer=self.tokenizer,
            text_queue=self.text_output_queue,
            audio_queue=self.audio_output_queue,
            tool_queue=self.tool_output_queue,
            session_id=None,  # Will be set per request
            skip_prompt=True,
            skip_special_tokens=True
        )
        self.logger.info("✅ VITA Text Streamer initialized")
        
        self._loaded = True
        self.logger.info(f"🎉 VITA Model Manager fully loaded from: {model_path}")
    
    def _find_latest_checkpoint(self, model_path: str) -> str:
        """Find the latest checkpoint in the model directory."""
        if not os.path.isdir(model_path):
            return model_path
        
        # Find all checkpoint directories
        checkpoint_dirs = glob.glob(os.path.join(model_path, "checkpoint-*"))
        
        if not checkpoint_dirs:
            return model_path
        
        # Extract checkpoint numbers and sort
        def extract_ckpt_num(ckpt_path):
            try:
                return int(os.path.basename(ckpt_path).split('-')[-1])
            except Exception:
                return -1
        
        checkpoint_dirs = sorted(checkpoint_dirs, key=extract_ckpt_num)
        latest_ckpt = checkpoint_dirs[-1]
        
        self.logger.info(f"🔍 Found {len(checkpoint_dirs)} checkpoints, using latest: {latest_ckpt}")
        return latest_ckpt


    def is_loaded(self) -> bool:
        return self._loaded

    def reset_state(self) -> None:
        # Reset any conversation/session state here
        self.logger.info("🔄 Model state reset")

    def process_multimodal(self, text: str = None, images: list = None, audio: str = None, session_id: str = None) -> str:
        """Process multimodal input and generate streaming text and audio response."""
        # self.logger.info(f"📝 Processing multimodal input for session {session_id}:")
        self.logger.info(f"   Text:\n---\n{text}\n---")
        self.logger.info(f"   N Images:\n---\n{len(images) if images else 0}\n---")
        self.logger.info(f"   Audio Samples:\n---\n{len(audio) if audio else 0}\n---")
        
        try:
            # Create a fresh conversation template for each request
            conv = conv_templates["mixtral_two"].copy()
            
            # Ensure system array has at least 3 elements
            while len(conv.system) < 3:
                conv.system.append("")
            
            conv.system[0] = "\n-You are a helpful assistant. Follow the request of the user.\n-You have the ability to see the images and hear the audio."
            conv.system[1] = "\n-You are a helpful assistant. Follow the request of the user.\n-You have the ability to see the images and hear the audio."
            conv.system[2] = "\n-You are a helpful assistant. Follow the request of the user.\n-You have the ability to see the images and hear the audio."
            
            # Build user message with multimodal tokens (following video_audio_demo.py pattern)
            user_text = text if text is not None else ""
            
            # Add image tokens at the beginning if images are provided
            if images is not None and len(images) > 0:
                user_text = "<image>" * len(images) + "\n" + user_text
            
            # Add audio token at the END if audio is provided (following reference pattern)
            if audio is not None:
                user_text = user_text + "<audio>"
            
            conv.append_message(conv.roles[0], user_text)
            conv.append_message(conv.roles[1], None)
            
            # Determine modality for prompt generation (based on visual content only)
            # Note: modality in VITA is about visual content (lang/image/video), not audio
            if images is not None and len(images) > 0:
                modality = "video"  # Use "video" for image+audio or just images
            else:
                modality = "lang"  # Use "lang" for text-only or audio-only
            
            # Get prompt
            prompt = conv.get_prompt(modality)
            self.logger.info(f"🔤 Generated prompt ({modality}):\n---\n{prompt}\n---")
            
            # Process images if provided (following video_audio_demo.py pattern)
            if images is not None and len(images) > 0:
                processed_images = self._process_images(images)
                self.logger.info(f"🖼️ Processed {len(processed_images)} images")
            else:
                # Create dummy image tensor when no images (following reference)
                processed_images = torch.zeros((1, 3, 448, 448)).to(dtype=self.model.dtype, device="cuda")
                self.logger.info(f"🖼️ Using dummy image (no image input provided)")
            
            # Process audio if provided (following video_audio_demo.py pattern)
            # ALWAYS create audio dict (dummy or real)
            if audio is not None:
                # Real audio processing
                processed_audio = self._process_audio(audio)
                self.logger.info(f"🎵 Processed real audio input")
            else:
                # Create dummy audio (following reference: video_audio_demo.py:202-212)
                dummy_audio = torch.zeros(1, 400, 80)
                dummy_length = torch.tensor([400])
                dummy_llm_lens = torch.tensor([60])
                processed_audio = {
                    "audios": dummy_audio.half().cuda(),
                    "lengths": dummy_length.half().cuda(),
                    "lengths_for_llm": dummy_llm_lens.cuda()
                }
                self.logger.info(f"🎵 Using dummy audio (no audio input provided)")

            # Tokenize using tokenizer_image_audio_token for multimodal inputs
            if audio is not None or (images is not None and len(images) > 0):
                input_ids = tokenizer_image_audio_token(
                    prompt, 
                    self.tokenizer, 
                    IMAGE_TOKEN_INDEX, 
                    AUDIO_TOKEN_INDEX,
                    return_tensors="pt"
                ).unsqueeze(0).to(self.model.device)
            else:
                input_ids = self.tokenizer.encode(prompt, return_tensors="pt").to(self.model.device)
            
            # Generate response using TextStreamer
            # self.logger.info(f"🔍 Debug: input_ids.shape={input_ids.shape}")
            
            # Reset sentence buffer for new session
            self.streamer.sentence_buffer = ""
            
            # Set session_id for the streamer
            self.streamer.session_id = session_id
            if self.streamer.tts_manager:
                self.streamer.tts_manager.session_id = session_id
            
            # Generate with streaming (audio streaming is handled directly by StreamingTTS)
            with torch.no_grad():
                output_ids = self.model.generate(
                    inputs=input_ids,
                    images=processed_images,
                    audios=processed_audio,
                    sf_masks=None,
                    max_new_tokens=512,
                    do_sample=False,
                    temperature=0.01,
                    use_cache=True,
                    pad_token_id=self.tokenizer.eos_token_id,
                    streamer=self.streamer
                )
            
            # Decode full response for logging and conversation
            full_response = self.tokenizer.decode(output_ids[0], skip_special_tokens=True)

            # Add response to conversation
            conv.messages[-1][1] = full_response
            
            self.logger.info(f"✅ Generated streaming response:\n---\n{full_response}\n---")
            
            return full_response
            
        except Exception as e:
            import traceback
            self.logger.error(f"❌ Error processing multimodal input: {e}")
            self.logger.error(f"❌ Traceback: {traceback.format_exc()}")
            return f"Error: {str(e)}"
    
    def get_audio_chunk(self, timeout: float = 0.1) -> Optional[dict]:
        """Get the next audio chunk from the TTS manager."""
        if not self.tts_manager or not self.tts_manager.is_model_loaded():
            return None
        
        try:
            return self.tts_manager.get_audio_chunk(timeout=timeout)
        except Exception as e:
            self.logger.error(f"❌ Error getting audio chunk: {e}")
            return None

    def generate_tts_audio(self, text: str) -> Optional[np.ndarray]:
        """Generate audio from text using the TTS manager."""
        if not self.tts_manager or not self.tts_manager.is_model_loaded():
            self.logger.warning("⚠️ TTS manager not loaded, cannot generate audio")
            return None
        
        try:
            self.logger.info(f"🎵 Generating TTS audio for text: {text[:100]}...")
            audio_data = self.tts_manager.generate_audio(text)
            
            if audio_data is not None:
                self.logger.info(f"✅ Generated TTS audio: {len(audio_data)} samples")
                return audio_data
            else:
                self.logger.warning("⚠️ TTS audio generation returned None")
                return None
                
        except Exception as e:
            self.logger.error(f"❌ Error generating TTS audio: {e}")
            return None
    
    def _process_images(self, image_paths: list):
        """Process image files and return processed images."""
        processed_images = []
        for image_path in image_paths:
            if os.path.exists(image_path):
                try:
                    # Load and process image using image processor
                    from PIL import Image
                    image = Image.open(image_path).convert("RGB")
                    processed_image = self.image_processor(image)
                    processed_images.append(processed_image)
                    self.logger.info(f"🖼️ Processed image: {image_path}")
                except Exception as e:
                    self.logger.error(f"❌ Error processing image {image_path}: {e}")
            else:
                self.logger.error(f"❌ Image file not found: {image_path}")
        return processed_images
    
    def _process_audio(self, audio_input):
        """
        Process audio input using audio_processor and return processed audio dict.
        
        Args:
            audio_input: Can be either:
                - str: path to audio file
                - bytes: raw audio data (int16 PCM, assumed 16kHz)
                - tuple: (audio_bytes, audio_sample_rate) - will save as temp file
                
        Returns:
            dict: processed audio dict with keys: 'audios', 'lengths', 'lengths_for_llm'
        """
        try:
            import tempfile
            import torch
            
            # Convert input to audio file path
            audio_path = None
            temp_file = None
            
            if isinstance(audio_input, str):
                # Already a file path
                if os.path.exists(audio_input):
                    audio_path = audio_input
                else:
                    self.logger.error(f"❌ Audio file not found: {audio_input}")
                    return None
                    
            elif isinstance(audio_input, (bytes, bytearray)) or \
                 (isinstance(audio_input, tuple) and len(audio_input) == 2):
                # Save bytes to temporary WAV file for audio_processor
                import soundfile as sf
                import numpy as np
                
                if isinstance(audio_input, tuple):
                    audio_bytes, audio_sample_rate = audio_input
                else:
                    audio_bytes = audio_input
                    audio_sample_rate = 16000  # Assume 16kHz for raw bytes
                
                # Convert bytes to audio array
                audio_int16 = np.frombuffer(audio_bytes, dtype=np.int16)
                audio_float = audio_int16.astype(np.float32) / 32768.0
                
                # Save to temporary file
                temp_file = tempfile.NamedTemporaryFile(suffix='.wav', delete=False)
                sf.write(temp_file.name, audio_float, audio_sample_rate)
                audio_path = temp_file.name
                temp_file.close()
                self.logger.info(f"🎵 Saved audio bytes to temp file: {audio_path}")
            else:
                self.logger.error(f"❌ Unsupported audio input type: {type(audio_input)}")
                return None
            
            # Process audio using audio_processor
            audio, audio_for_llm_lens = self.audio_processor.process(audio_path)
            audio_length = audio.shape[0]
            
            # Prepare audio dict as expected by model
            audio = torch.unsqueeze(audio, dim=0)
            audio_length = torch.unsqueeze(torch.tensor(audio_length), dim=0)
            audio_for_llm_lens = torch.unsqueeze(torch.tensor(audio_for_llm_lens), dim=0)
            
            audios = {
                "audios": audio.half().cuda(),
                "lengths": audio_length.half().cuda(),
                "lengths_for_llm": audio_for_llm_lens.cuda()
            }
            
            self.logger.info(f"🎵 Processed audio: shape={audio.shape}, length={audio_length.item()}, llm_lens={audio_for_llm_lens.item()}")
            
            # Clean up temp file if created
            if temp_file is not None:
                try:
                    os.unlink(audio_path)
                except:
                    pass
            
            return audios
                
        except Exception as e:
            self.logger.error(f"❌ Error processing audio: {e}")
            import traceback
            self.logger.error(f"❌ Traceback: {traceback.format_exc()}")
            return None

    def _process_requests(self):
        """Main processing loop for handling requests from listener."""
        # self.logger.info("🔄 Model manager starting request processing loop...")
        
        while not self.stop_event.is_set():
            try:
                # Get request from listener
                request = self.input_queue.get(timeout=0.1)
                if not request:
                    continue
                
                # self.logger.info(f"📨 Received request from server: {request.get('type', 'unknown')} for session {request.get('session_id', 'unknown')}")
                    
                request_type = request.get("type")
                session_id = request.get("session_id")
                
                if request_type == "multimodal":
                    # Extract multimodal input - all can be None
                    text_input = request.get("text")  # Can be None
                    images_input = request.get("images")    # Can be None
                    audio_bytes = request.get("audio")      # Can be None
                    audio_sample_rate = request.get("audio_sample_rate", 16000)  # Default to 16kHz
                    
                    # Prepare audio input (tuple format: (bytes, audio_sample_rate) if audio exists)
                    audio_input = (audio_bytes, audio_sample_rate) if audio_bytes is not None else None
                    
                    # Process multimodal input and generate response
                    # Text and audio are now streamed directly by VITATextStreamer
                    response_text = self.process_multimodal(text_input, images_input, audio_input, session_id)
                    
                    # self.logger.info(f"✅ Multimodal processing complete for session {session_id}")
                    
                elif request_type == "reset_state":
                    self.reset_state()
                    
                    # Send confirmation back to text output queue
                    response = {
                        "type": "reset_confirmed",
                        "session_id": session_id
                    }
                    self.text_output_queue.put(response)
                    
            except Empty:
                continue
            except Exception as e:
                self.logger.error(f"❌ Error processing request: {e}")
                # Send error response to text output queue
                error_response = {
                    "type": "error",
                    "session_id": request.get("session_id") if 'request' in locals() else None,
                    "message": str(e)
                }
                self.text_output_queue.put(error_response)

    def run(self):
        """Start the model manager processing loop."""
        self._process_requests()

    def cleanup(self) -> None:
        # Free resources
        self.logger.info("🧹 Model manager cleaning up resources...")
        pass


def model_process(model_path, input_queue, text_output_queue, audio_output_queue, tool_output_queue, stop_event, log_dir=None, debug=False):
    """Process function for VITAModelManager."""
    model_manager = VITAModelManager(model_path, input_queue, text_output_queue, audio_output_queue, tool_output_queue, stop_event, log_dir, debug)
    model_manager.run()
