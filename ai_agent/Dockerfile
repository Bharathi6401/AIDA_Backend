FROM python:3.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# System deps for llama-cpp and psycopg2
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential cmake git libgl1 \
    && pip install --no-cache-dir llama-cpp-python==0.2.90 \
    && rm -rf /var/lib/apt/lists/* /root/.cache/pip

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# Copy ai_agent service code
COPY . /app

# Default env (override in compose)
ENV HOST=0.0.0.0 \
    PORT=8000 \
    DB_HOST=postgres \
    DB_PORT=5432 \
    DB_NAME=postgres \
    DB_USER=postgres \
    DB_PASSWORD=postgres \
    AI_MODEL_PATH=/models/Phi-3-mini-4k-instruct-q4.gguf \
    N_THREADS=4

EXPOSE 8000

# Run FastAPI with uvicorn
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]


