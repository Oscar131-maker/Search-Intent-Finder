# Stage 1: Build frontend
FROM node:20-alpine AS frontend-build
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Python backend + serve built frontend
FROM python:3.13-slim
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libpq-dev && \
    rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend code
COPY backend/ .

# Copy built frontend into backend/static
COPY --from=frontend-build /app/frontend/dist ./static

# Create necessary directories
RUN mkdir -p uploads results

# Railway sets PORT env var dynamically
ENV PORT=8000
EXPOSE ${PORT}

# Start server (shell form to expand $PORT)
CMD uvicorn main:app --host 0.0.0.0 --port $PORT
