ARG OPENCLAW_UPSTREAM_IMAGE=ghcr.io/openclaw/openclaw:latest
FROM ${OPENCLAW_UPSTREAM_IMAGE}

USER root

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        bash \
        ca-certificates \
        curl \
    && rm -rf /var/lib/apt/lists/*

COPY --chown=node:node openclaw-runtime-skills/ /app/skills/
COPY --chown=node:node docker/openclaw/plugins/metaso/ /app/plugins/metaso/

USER node
WORKDIR /app

RUN openclaw plugins install -l /app/plugins/metaso
