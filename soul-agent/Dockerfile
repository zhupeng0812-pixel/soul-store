FROM python:3.12-slim

WORKDIR /app

# Install uv
RUN pip install --no-cache-dir uv

# Copy dependency files and install deps (excluding the project itself for layer caching)
COPY pyproject.toml uv.lock* README.md ./
RUN uv sync --no-dev --no-install-project --frozen 2>/dev/null || uv sync --no-dev --no-install-project

# Copy source and install the project
COPY soul_agent/ ./soul_agent/
RUN uv sync --no-dev --frozen 2>/dev/null || uv sync --no-dev

# Default command (can be overridden)
ENTRYPOINT ["uv", "run", "soul-agent"]
CMD ["--help"]
