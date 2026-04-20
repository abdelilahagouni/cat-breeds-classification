# Use Python 3.11 Slim for a smaller footprint
FROM python:3.11-slim

# System dependencies for OpenCV, Pillow, and PostgreSQL
RUN apt-get update && apt-get install -y \
    libpq-dev \
    build-essential \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libjpeg-dev \
    zlib1g-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Upgrade pip
RUN pip install --no-cache-dir --upgrade pip setuptools wheel

# Install Torch/Torchvision CPU version first (Big layer, cache it)
RUN pip install --no-cache-dir torch torchvision \
    --index-url https://download.pytorch.org/whl/cpu

# Install remaining requirements
COPY requirements.txt .
RUN sed -i '/torch/d' requirements.txt && \
    pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Environment setup
RUN mkdir -p app/uploads && chmod 777 app/uploads

# Expose port
EXPOSE 5000

# Gunicorn serving with optimized worker count for CPU
CMD ["gunicorn", "--workers", "2", "--threads", "4", "--bind", "0.0.0.0:5000", "app.app:app"]
