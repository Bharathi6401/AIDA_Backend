# ==============================================
# STAGE 1: BUILDER (has nvcc + compiler)
# ==============================================
FROM nvidia/cuda:12.2.0-devel-ubuntu22.04 AS builder

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 python3-pip python3-venv python3-dev \
    build-essential cmake git curl pkg-config ca-certificates && \
    rm -rf /var/lib/apt/lists/*

# Ensure python exists
RUN ln -s /usr/bin/python3 /usr/bin/python

# Create virtualenv
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Upgrade pip tools
RUN pip install --upgrade pip setuptools wheel scikit-build-core

# ===============================
# CUDA build flags for llama.cpp
# ===============================

# RTX 3090 = compute capability 8.6
ARG GGML_CUDA_ARCH=86

# IMPORTANT: force using CUDA stub libs so linking works inside Docker
ENV LD_LIBRARY_PATH="/usr/local/cuda/lib64/stubs:${LD_LIBRARY_PATH}"

ENV CMAKE_ARGS="\
  -DGGML_CUDA=on \
  -DGGML_CUDA_F16=on \
  -DGGML_CUDA_FORCE_DMMV=on \
  -DGGML_CUDA_NO_NVRTC=on \
  -DGGML_CUDA_ARCH=${GGML_CUDA_ARCH} \
  -DCUDAToolkit_ROOT=/usr/local/cuda \
  -DCMAKE_LIBRARY_PATH=/usr/local/cuda/lib64/stubs \
  -DCMAKE_CUDA_IMPLICIT_LINK_DIRECTORIES=/usr/local/cuda/lib64/stubs \
"

# Build llama-cpp-python with CUDA (now works)
RUN pip install --no-cache-dir --force-reinstall "llama-cpp-python==0.2.90"



# ==============================================
# STAGE 2: RUNTIME (small image)
# ==============================================
FROM nvidia/cuda:12.2.0-runtime-ubuntu22.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 python3-pip python3-venv libstdc++6 ca-certificates && \
    rm -rf /var/lib/apt/lists/*

# Ensure python exists
RUN ln -s /usr/bin/python3 /usr/bin/python

# Copy the virtualenv from builder
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

WORKDIR /app
COPY . /app

CMD ["python", "main.py"]
