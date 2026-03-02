FROM python:3.12-slim

WORKDIR /app

# Install uv
RUN pip install --no-cache-dir uv

# Copy dependency files
COPY pyproject.toml uv.lock* ./

# Install dependencies (no dev deps)
RUN uv sync --no-dev --frozen 2>/dev/null || uv sync --no-dev

# Copy source
COPY soul_agent/ ./soul_agent/

# Default command (can be overridden)
ENTRYPOINT ["uv", "run", "soul-agent"]
CMD ["--help"]
