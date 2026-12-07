# KARDON headless core: API + очередь импорта без настольного интерфейса.
# Не содержит драйверов автопилота и команд управления полётом.
#
#   docker build -f deploy/Dockerfile -t kardon-core .
#   docker run --rm -p 127.0.0.1:8765:8765 \
#     -v /data/kardon:/var/lib/kardon \
#     -v /opt/models:/opt/kardon/models:ro kardon-core
#
# Для Jetson нужен NVIDIA Container Toolkit и совместимый базовый образ.

FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    KARDON_DATA_DIR=/var/lib/kardon \
    KARDON_RESULTS_DB=/var/lib/kardon/results.db \
    KARDON_MODELS_DIR=/opt/kardon/models

WORKDIR /opt/kardon

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements/requirements-analyzer.txt requirements/requirements-analyzer.txt
RUN pip install --no-cache-dir -r requirements/requirements-analyzer.txt cryptography psutil

COPY app ./app
COPY web ./web
COPY swarm ./swarm
COPY models/registry.json ./models/registry.json
COPY deploy/kardon-capture.service ./docs/kardon-capture.service

RUN mkdir -p /var/lib/kardon && useradd --system --home /var/lib/kardon kardon \
    && chown -R kardon:kardon /var/lib/kardon

USER kardon
EXPOSE 8765

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8765/api/health', timeout=4)"

CMD ["python", "-m", "uvicorn", "web.server:app", "--host", "127.0.0.1", "--port", "8765", "--log-level", "warning"]
