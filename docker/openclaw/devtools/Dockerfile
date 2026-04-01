FROM ghcr.io/openclaw/openclaw@sha256:05f1a6f1c2fa6abde75a64a99e465b16c62a95579173416fdee97045fc0f48e0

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

COPY runtime-skill-whitelist.txt /tmp/runtime-skill-whitelist.txt
COPY rebuild-runtime-skills.sh /tmp/rebuild-runtime-skills.sh

RUN bash /tmp/rebuild-runtime-skills.sh /tmp/runtime-skill-whitelist.txt

COPY --chown=node:node runtime-skills/ /app/skills/
COPY --chown=node:node plugins/metaso/ /app/plugins/metaso/
RUN chmod -R u=rwX,go=rX /app/plugins/metaso

USER node
WORKDIR /app

RUN openclaw plugins install -l /app/plugins/metaso
