FROM vllm/vllm-openai:latest-aarch64

# Avoid prompts from apt
ENV DEBIAN_FRONTEND=noninteractive

# Set environment variables
ENV CUDA_HOME=/usr/local/cuda
ENV PATH=${CUDA_HOME}/bin:${PATH}
ENV LD_LIBRARY_PATH=${CUDA_HOME}/lib64:${LD_LIBRARY_PATH}

RUN update-alternatives --install /usr/bin/python python /usr/bin/python3.12 1
RUN update-alternatives --set python /usr/bin/python3.12

# Install xformers which is required by VITA
RUN pip install xformers
RUN pip install flash markupsafe blinker==1.4 flask_socketio huggingface_hub
RUN pip install onnxruntime
RUN apt update && apt install -y portaudio19-dev python3-dev && pip install pyaudio
RUN pip install librosa

RUN git clone --recursive https://github.com/dmlc/decord.git /decord
RUN apt install -y \
  ffmpeg pkg-config cmake build-essential \
  libavcodec-dev libavformat-dev libavutil-dev libswscale-dev \
  libavdevice-dev libavfilter-dev
RUN cd /decord && mkdir build && cd build && cmake .. && make -j$(nproc) 
RUN cd /decord/python && pip install -e .

# Set working directory
WORKDIR /workspace

# Set the default command to keep container running
CMD ["tail", "-f", "/dev/null"]
