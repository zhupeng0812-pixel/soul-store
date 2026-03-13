ARG OPENCLAW_RUNTIME_BASE_IMAGE=ghcr.io/openclaw/openclaw:latest
FROM ${OPENCLAW_RUNTIME_BASE_IMAGE}

USER root

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        bash \
        ca-certificates \
        curl \
        git \
        jq \
        procps \
        python3 \
        python3-pip \
        ripgrep \
        unzip \
        zip \
    && rm -rf /var/lib/apt/lists/*

USER node
WORKDIR /app
