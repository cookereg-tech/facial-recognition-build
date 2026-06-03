# Backend image (API + worker share it). Includes the CV stack.
FROM python:3.11-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

# System libs needed by opencv / onnxruntime / insightface.
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libglib2.0-0 libgomp1 curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Non-root runtime user; pre-create the media + model dirs.
RUN useradd -m crs && mkdir -p /data/media /home/crs/.insightface && chown -R crs /data /app /home/crs
USER crs

ENV CRS_MEDIA_ROOT=/data/media \
    INSIGHTFACE_ROOT=/home/crs/.insightface

EXPOSE 8000

# Default command runs the API. The worker service overrides this (see compose).
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
