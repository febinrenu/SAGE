FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DJANGO_SETTINGS_MODULE=config.settings.prod \
    FASTEMBED_CACHE_PATH=/opt/models

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

# Fetch the embedding model at build time so the container never downloads it at start-up.
RUN python -c "from fastembed import TextEmbedding; TextEmbedding('BAAI/bge-small-en-v1.5')"

COPY . .

RUN useradd --create-home --uid 10001 sage \
    && mkdir -p /data \
    && chown -R sage:sage /app /opt/models /data
USER sage

EXPOSE 8000

# SAGE_INGEST_ON_START=true parses the knowledge base on boot (idempotent and incremental).
CMD ["sh", "-c", "python manage.py migrate --noinput && if [ \"$SAGE_INGEST_ON_START\" = \"true\" ]; then python manage.py ingest_kb; fi && exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 2 --timeout 120"]
