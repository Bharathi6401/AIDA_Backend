FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# System deps for faiss/pymupdf
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential cmake git libgl1 \
    && pip install --no-cache-dir llama-cpp-python==0.2.90 \
    && rm -rf /var/lib/apt/lists/* /root/.cache/pip

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# Copy AI service code (entire ai/ context)
COPY . /app

# Default environment (override in compose)
ENV AI_HOST=0.0.0.0 \
    AI_PORT=8000 \
    CHAT_HOST=0.0.0.0 \
    CHAT_PORT=8000 \
    MEDIA_ROOT=/home/uploads \
    DB_HOST=postgres \
    DB_PORT=5432 \
    DB_NAME=postgres \
    DB_USER=postgres \
    DB_PASSWORD=postgres

EXPOSE 8000 8000

# By default run extractor; override CMD to run chat: `python chat.py`
CMD ["python", "main.py"]
