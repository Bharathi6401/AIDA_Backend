# -------------------------
# Stage 1: Build
# -------------------------
FROM nvidia/cuda:12.2.0-devel-ubuntu22.04 AS builder

RUN apt-get update && apt-get install -y \
    python3 python3-pip python3-dev git cmake build-essential \
    && ln -sf /usr/bin/python3 /usr/bin/python \
    && rm -rf /var/lib/apt/lists/*

RUN pip3 install --upgrade pip setuptools wheel

ENV CMAKE_ARGS="-DGGML_CUDA=on"
ENV FORCE_CMAKE=1

RUN pip install \
    llama-cpp-python==0.2.83 \
    --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cu122/

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt


# -------------------------
# Stage 2: Runtime (SMALL)
# -------------------------
FROM nvidia/cuda:12.2.0-runtime-ubuntu22.04

RUN apt-get update && apt-get install -y \
    python3 python3-pip \
    && ln -sf /usr/bin/python3 /usr/bin/python \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy only installed Python packages
COPY --from=builder /usr/local/lib/python3.10/dist-packages \
    /usr/local/lib/python3.10/dist-packages
COPY --from=builder /usr/local/bin /usr/local/bin

COPY . .

CMD ["python", "main.py"]




#  FROM nvidia/cuda:12.2.0-devel-ubuntu22.04

# RUN apt-get update && apt-get install -y \
#     python3 python3-pip python3-dev git cmake build-essential \
#     && ln -sf /usr/bin/python3 /usr/bin/python \
#     && rm -rf /var/lib/apt/lists/*

# RUN pip3 install --upgrade pip setuptools wheel

# ENV CMAKE_ARGS="-DGGML_CUDA=on"
# ENV FORCE_CMAKE=1

# RUN pip install --force-reinstall \
#     llama-cpp-python==0.2.83 \
#     --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cu122/

# WORKDIR /app
# COPY requirements.txt .
# RUN pip install -r requirements.txt

# COPY . .

# CMD ["python", "main.py"]
