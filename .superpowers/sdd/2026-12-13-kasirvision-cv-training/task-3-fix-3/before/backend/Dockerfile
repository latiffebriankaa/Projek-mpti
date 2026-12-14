FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
COPY backend/requirements.txt .
RUN pip install -r requirements.txt
# Mode YOLO: bangun dengan  --build-arg INSTALL_YOLO=1  (menarik torch, ukuran image besar)
ARG INSTALL_YOLO=0
RUN if [ "$INSTALL_YOLO" = "1" ]; then \
      pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu && pip install ultralytics; \
    fi
COPY backend/app ./backend/app
COPY backend/migrations ./backend/migrations
COPY backend/alembic.ini ./backend/alembic.ini
COPY training ./training
COPY models ./models
ENV KV_DATA_DIR=/data KV_FRONTEND_DIR=/app/frontend/dist
WORKDIR /app/backend
EXPOSE 8000
CMD ["sh", "-c", "python -m app.migrate upgrade && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers"]
