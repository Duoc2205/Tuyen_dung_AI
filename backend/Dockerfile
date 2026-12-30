# Build từ gốc repo: docker compose build backend
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-vie \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt constraints.txt ./
COPY backend/requirements.txt ./requirements-backend.txt
# constraints.txt khóa phiên bản; kho pytorch cho bản torch chỉ CPU (2.x+cpu được ưu tiên hơn bản CUDA cùng số trên PyPI)
RUN pip install --no-cache-dir -c constraints.txt --extra-index-url https://download.pytorch.org/whl/cpu \
    -r requirements.txt -r requirements-backend.txt
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir -e .
COPY backend ./backend
# từ điển kỹ năng của parser cần jobs_clean.parquet (mount khi chạy, xem docker-compose)
ENV UPLOAD_DIR=/app/uploads
EXPOSE 8000
CMD ["uvicorn", "app.main:asgi", "--host", "0.0.0.0", "--port", "8000", "--app-dir", "backend"]
