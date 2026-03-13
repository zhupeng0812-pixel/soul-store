# OpenClaw Runtime Images

This directory contains SoulStore-managed OpenClaw runtime image definitions.

Repository mapping:

- `openclaw-runtime-base` -> `docker/openclaw/base/Dockerfile`
- `openclaw-runtime-devtools` -> `docker/openclaw/devtools/Dockerfile`
- `openclaw-runtime-browser` -> `docker/openclaw/browser/Dockerfile`
- `openclaw-runtime-ocr` -> pending, not scaffolded yet

Build order:

1. Build `base`
2. Build `devtools` from the published `base` image
3. Build `browser` from the published `devtools` image

Recommended ACR build args:

- `openclaw-runtime-base`
  - Dockerfile: `docker/openclaw/base/Dockerfile`
  - Optional build arg: `OPENCLAW_UPSTREAM_IMAGE`
- `openclaw-runtime-devtools`
  - Dockerfile: `docker/openclaw/devtools/Dockerfile`
  - Build arg: `OPENCLAW_RUNTIME_BASE_IMAGE=<acr-registry>/soulstore-openclaw/openclaw-runtime-base:<tag>`
- `openclaw-runtime-browser`
  - Dockerfile: `docker/openclaw/browser/Dockerfile`
  - Build arg: `OPENCLAW_RUNTIME_DEVTOOLS_IMAGE=<acr-registry>/soulstore-openclaw/openclaw-runtime-devtools:<tag>`

Smoke tests:

- `docker/openclaw/base/smoke.sh`
- `docker/openclaw/devtools/smoke.sh`
- `docker/openclaw/browser/smoke.sh`

Notes:

- The upstream OpenClaw Docker image runs as the non-root `node` user by default.
- System packages are baked during image build and then the image switches back to `node`.
- `openclaw-runtime-ocr` is still required by `sec-012`, but is intentionally deferred until the first three repositories are validated end-to-end.
