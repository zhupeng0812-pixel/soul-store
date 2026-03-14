# OpenClaw Runtime Images

This directory contains SoulStore-managed OpenClaw runtime image definitions.

Repository mapping:

- `openclaw-runtime-base` -> `docker/openclaw/base/Dockerfile`
- `openclaw-runtime-devtools` -> `docker/openclaw/devtools/Dockerfile`
- `openclaw-runtime-browser` -> `docker/openclaw/browser/Dockerfile`
- `openclaw-runtime-ocr` -> pending, not scaffolded yet

Build order:

1. Build `base`
2. Build `devtools`
3. Build `browser`

Conceptually, `devtools` extends the minimal runtime and `browser` extends the devtools capability set.
For the current ACR canary path, `devtools` and `browser` are kept independently buildable from the upstream OpenClaw image so the console build rule does not depend on `ARG` substitution inside `FROM`.

Recommended ACR build inputs:

- `openclaw-runtime-base`
  - Dockerfile: `docker/openclaw/base/Dockerfile`
  - Optional build arg: `OPENCLAW_UPSTREAM_IMAGE`
- `openclaw-runtime-devtools`
  - Dockerfile: `docker/openclaw/devtools/Dockerfile`
- `openclaw-runtime-browser`
  - Dockerfile: `docker/openclaw/browser/Dockerfile`

Smoke tests:

- `docker/openclaw/base/smoke.sh`
- `docker/openclaw/devtools/smoke.sh`
- `docker/openclaw/browser/smoke.sh`

Notes:

- The upstream OpenClaw Docker image runs as the non-root `node` user by default.
- System packages are baked during image build and then the image switches back to `node`.
- The March 13, 2026 ACR canary showed that the console build rule did not reliably substitute custom build parameters into `FROM`, so the first ACR rollout avoids that dependency.
- `openclaw-runtime-ocr` is still required by `sec-012`, but is intentionally deferred until the first three repositories are validated end-to-end.
