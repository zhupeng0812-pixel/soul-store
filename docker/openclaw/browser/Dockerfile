FROM ghcr.io/openclaw/openclaw:latest

USER root

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        bash \
        ca-certificates \
        curl \
        chromium \
        fonts-liberation \
        fonts-noto-cjk \
        fonts-noto-color-emoji \
        git \
        libasound2 \
        libatk-bridge2.0-0 \
        libgbm1 \
        libgtk-3-0 \
        libnss3 \
        libxss1 \
        jq \
        procps \
        python3 \
        python3-pip \
        ripgrep \
        unzip \
        xdg-utils \
        zip \
    && npm install --global @steipete/summarize@0.12.0 \
    && npm cache clean --force \
    && rm -rf /var/lib/apt/lists/*

COPY docker/openclaw/runtime-skill-whitelist.txt /tmp/runtime-skill-whitelist.txt
COPY docker/openclaw/rebuild-runtime-skills.sh /tmp/rebuild-runtime-skills.sh

RUN bash /tmp/rebuild-runtime-skills.sh /tmp/runtime-skill-whitelist.txt

COPY --chown=node:node openclaw-runtime-skills/ /app/skills/
COPY --chown=node:node docker/openclaw/plugins/metaso/ /app/plugins/metaso/
RUN chmod -R u=rwX,go=rX /app/plugins/metaso

ENV PLAYWRIGHT_BROWSERS_PATH=/home/node/.cache/ms-playwright \
    PUPPETEER_SKIP_DOWNLOAD=1 \
    PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1

USER node
WORKDIR /app

RUN openclaw plugins install -l /app/plugins/metaso
