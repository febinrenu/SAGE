FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DJANGO_SETTINGS_MODULE=config.settings.prod \
    FASTEMBED_CACHE_PATH=/opt/models

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

# Fetch the embedding and re-ranking models at build time so the container never downloads them
# while serving.
RUN python -c "from fastembed import TextEmbedding; TextEmbedding('BAAI/bge-small-en-v1.5')"     && python -c "from fastembed.rerank.cross_encoder import TextCrossEncoder; TextCrossEncoder('Xenova/ms-marco-MiniLM-L-6-v2')"

COPY . .

RUN useradd --create-home --uid 10001 sage \
    && mkdir -p /data \
    && chown -R sage:sage /app /opt/models /data
USER sage

EXPOSE 8000

# SAGE_INGEST_ON_START=true builds the whole evidence layer on boot from the committed snapshot:
# it parses the knowledge base, loads the verified claims and recomputes every fact state, with no
# model key, and fails if a recomputed status differs from the snapshot. One worker keeps a single
# copy of the embedding model in memory and a single throttle window; threads serve concurrency.
CMD ["sh", "-c", "python manage.py migrate --noinput && if [ \"$SAGE_INGEST_ON_START\" = \"true\" ]; then python manage.py load_snapshot; fi && exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 1 --threads 4 --timeout 120"]
