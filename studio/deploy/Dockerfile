# studio host, for a VPS. Build from the folder that contains studio/ and pyproject.toml:
#   docker build -f studio/deploy/Dockerfile -t studio .
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends chromium fonts-liberation fonts-crosextra-carlito fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml ./
COPY studio ./studio
RUN pip install --no-cache-dir .
RUN useradd --create-home --uid 10001 studio && mkdir /data && chown studio /data
USER studio
# the container is the sandbox, so Chrome runs without its own
ENV STUDIO_CHROME=/usr/bin/chromium STUDIO_CHROME_NO_SANDBOX=1 STUDIO_WORKSPACE=/data
VOLUME /data
# Listens on all interfaces inside the container network only; docker-compose publishes no port.
# The Cloudflare Tunnel container is the one way in.
CMD ["sh", "-c", "studio init /data >/dev/null 2>&1; exec studio host --workspace /data --bind 0.0.0.0 --allow-public-bind --port 8780"]
