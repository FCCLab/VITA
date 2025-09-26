FROM vllm/vllm-openai:latest-aarch64

RUN ln -s /usr/bin/python3.12 /usr/bin/python

# change directory to anywher you like, in verl source code directory is not recommended
RUN git clone https://github.com/NVIDIA/apex.git /apex
RUN cd /apex && MAX_JOB=32 pip install -v --disable-pip-version-check --no-cache-dir --no-build-isolation --config-settings "--build-option=--cpp_ext" --config-settings "--build-option=--cuda_ext" ./

RUN git clone https://github.com/volcengine/verl.git /verl
RUN cd /verl && git checkout 14c397f474f1c5de232a36ab4752794b2eb8b3d7
RUN cd /verl && USE_MEGATRON=0 bash scripts/install_vllm_sglang_mcore.sh
RUN cd /verl && pip install --no-deps -e .

COPY requirements.txt /requirements.txt
RUN cd / && pip install -r requirements.txt
RUN pip install flash-attn --no-build-isolation

RUN pip3 install --no-deps --no-cache-dir --no-build-isolation git+https://github.com/NVIDIA/Megatron-LM.git@core_v0.13.0

# Copy and apply the patch to fix torch_dtype compatibility issue
COPY verl.patch /verl.patch
RUN cd /verl && patch -p1 < /verl.patch 
