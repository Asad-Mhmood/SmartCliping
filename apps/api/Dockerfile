FROM python:3.11-slim

# Install FFmpeg and system deps
RUN apt-get update && apt-get install -y \
    ffmpeg \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy requirements and install
COPY apps/api/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

# Copy source
COPY apps/api /app/apps/api
COPY packages /app/packages
COPY workers /app/workers

WORKDIR /app/apps/api

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
