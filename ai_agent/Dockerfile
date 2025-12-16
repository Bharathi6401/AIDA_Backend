# Dockerfile

# Lightweight Python base image
FROM python:3.12-slim

# Avoid .pyc + ensure logs are flushed
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install system deps (for psycopg2, etc.)
RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first (better build cache)
COPY requirements.txt .

# Install Python deps
RUN pip install -r requirements.txt

# Copy rest of the project
COPY . .

# Expose uvicorn port
EXPOSE 8000

# Default command: run FastAPI with uvicorn
CMD ["uvicorn", "ai_agent.app.main:app", "--host", "0.0.0.0", "--port", "8000"]

