FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    libosmesa6-dev libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend ./backend
COPY config ./config
COPY data ./data
COPY simulators ./simulators

ENV PYTHONPATH=/app/backend
ENV MUJOCO_GL=osmesa

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
