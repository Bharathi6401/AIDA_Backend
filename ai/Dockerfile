FROM python:3.11-slim

# Install system dependencies + CUDA runtime + cuBLAS
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential cmake git curl libgl1 \
    nvidia-cuda-toolkit \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install GPU build of llama-cpp-python (cuBLAS)
RUN pip install --no-cache-dir --upgrade pip
RUN pip install --no-cache-dir llama-cpp-python==0.2.90 \
    --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cu122

# Install your project dependencies
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# Copy your code
COPY . /app

ENV AI_HOST=0.0.0.0 \
    AI_PORT=8000

EXPOSE 8000

CMD ["python", "main.py"]
