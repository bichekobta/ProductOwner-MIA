FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app

RUN apt-get update && \
    apt-get install -y --no-install-recommends git curl ca-certificates nodejs npm procps && \
    rm -rf /var/lib/apt/lists/*

# Install shared libraries
COPY services/shared/atlassian-client /shared/atlassian-client
RUN pip install --no-cache-dir -e /shared/atlassian-client

COPY services/shared/github-client /shared/github-client
RUN pip install --no-cache-dir -e /shared/github-client

COPY services/core/agent-layer/developer-agent/requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt && rm requirements.txt

# Install Codex CLI globally (pinned version)
ARG CODEX_VERSION=0.87.0
RUN npm install -g @openai/codex@${CODEX_VERSION} && \
    codex --version

COPY libs /app/libs
COPY scripts /app/scripts
COPY services/core/shared /app/shared
COPY services/core/agent-layer/developer-agent/app /app/app
COPY services/core/agent-layer/developer-agent/tests /app/tests
COPY services/core/agent-layer/developer-agent/pytest.ini /app/pytest.ini

RUN chmod +x /app/app/entrypoint.sh

ENTRYPOINT ["/app/app/entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8202"]
