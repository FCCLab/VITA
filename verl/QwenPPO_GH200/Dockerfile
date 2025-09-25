FROM vllm/vllm-openai:latest-aarch64

RUN ln -s /usr/bin/python3.10 /usr/bin/python

# change directory to anywher you like, in verl source code directory is not recommended
RUN git clone https://github.com/NVIDIA/apex.git
RUN cd apex && MAX_JOB=32 pip install -v --disable-pip-version-check --no-cache-dir --no-build-isolation --config-settings "--build-option=--cpp_ext" --config-settings "--build-option=--cuda_ext" ./

COPY 3thrdparties/verl /verl
RUN cd /verl && USE_MEGATRON=0 bash scripts/install_vllm_sglang_mcore.sh
RUN cd /verl && pip install --no-deps -e .

COPY verl/QwenPPO_GH200/requirements.txt /verl/QwenPPO_GH200/requirements.txt
RUN cd /verl/QwenPPO_GH200 && pip install -r requirements.txt
RUN pip install flash-attn --no-build-isolation

RUN rm -rf /usr/bin/python
RUN ln -s /usr/bin/python3.12 /usr/bin/python
