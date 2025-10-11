import os
import sys
import time
import wave

try:
    import simpleaudio as sa
except ImportError:
    print("The 'simpleaudio' package is required for playback. Install it via pip:\n    pip install simpleaudio")
    sys.exit(1)

AUDIO_FILE = "../server/asset/luvvoice-describe-what-you-see.mp3"

def get_wav_from_mp3(mp3_path):
    """
    Convert an MP3 file to a WAV data buffer.
    Requires 'pydub' and ffmpeg.
    """
    try:
        from pydub import AudioSegment
    except ImportError:
        print("The 'pydub' package is required for MP3 playback. Install it via pip:\n    pip install pydub")
        sys.exit(1)
    if not os.path.exists(mp3_path):
        print(f"[ERROR] File does not exist: {mp3_path}")
        sys.exit(1)

    audio = AudioSegment.from_mp3(mp3_path)
    wav_data = audio.export(format="wav")
    return wav_data

def play_audio(mp3_path):
    print(f"Playing audio file: {mp3_path}")
    wav_buffer = get_wav_from_mp3(mp3_path)
    wav_buffer.seek(0)
    
    # Open the buffer as a wave file
    with wave.open(wav_buffer, 'rb') as wav_file:
        wave_obj = sa.WaveObject.from_wave_read(wav_file)
        play_obj = wave_obj.play()
        play_obj.wait_done()
    
    print("Playback finished.")

if __name__ == "__main__":
    play_audio(AUDIO_FILE)
