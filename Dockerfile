FROM python:3.14-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HOME=/var/lib/kuberweaver KUBERWEAVER_STATE_DIR=/var/lib/kuberweaver \
    KUBERWEAVER_DATABASE_URL_FILE=/run/kuberweaver/credentials/database-url

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -g 10001 kuberweaver \
    && useradd -u 10001 -g 10001 -d /var/lib/kuberweaver -s /usr/sbin/nologin kuberweaver \
    && install -d -m 0700 -o 10001 -g 10001 /var/lib/kuberweaver

COPY requirements.txt requirements-postgresql.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt -r requirements-postgresql.txt

COPY pyproject.toml ./
COPY kw ./kw
RUN python -m pip install --no-cache-dir --no-deps .
COPY backend ./backend
COPY modules ./modules
COPY blueprints ./blueprints
COPY ops/docker/bootstrap.py ops/docker/start.py ./ops/docker/

USER 10001:10001
EXPOSE 8088
CMD ["python", "-m", "ops.docker.start"]
