FROM python:3.11-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    OMP_NUM_THREADS=4 \
    COMMENT_DB_PATH=/app/state/comments.sqlite3

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 studio \
    && useradd --uid 10001 --gid studio --create-home studio

COPY requirements.txt requirements-vision.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt -r requirements-vision.txt

COPY backend ./backend
COPY scripts/fetch_vision_assets.py ./scripts/fetch_vision_assets.py
RUN python -m scripts.fetch_vision_assets \
    && chown -R studio:studio data/local/vision

COPY frontend ./frontend
COPY .streamlit ./.streamlit
COPY data/analytics/results.json ./data/analytics/results.json

RUN mkdir -p /app/state && chown studio:studio /app/state

USER studio
EXPOSE 8000 8501
CMD ["python", "-m", "uvicorn", "backend.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
