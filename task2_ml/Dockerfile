# ── Build stage ──
# Use slim variant: smaller image, no dev tools
FROM python:3.11-slim AS base

# Prevents .pyc files and enables unbuffered stdout (important for Docker logs)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependencies first (layer caching – only re-runs if requirements change)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code
COPY . .

# ── Runtime config ──
# DATA_PATH: path to CSV inside container (mounted via volume or COPY)
ENV DATA_PATH=/app/data/python_task_data.csv

# Expose FastAPI port
EXPOSE 8000

# Health check: Docker will restart container if /health stops responding
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"

# Default command: run the API server
# --host 0.0.0.0 makes it reachable from outside the container
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]