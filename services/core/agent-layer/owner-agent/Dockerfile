FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app

# Install shared Atlassian client first
COPY services/shared/atlassian-client /shared/atlassian-client
RUN pip install --no-cache-dir -e /shared/atlassian-client

# Install shared diagram renderer
COPY services/shared/diagram-renderer /shared/diagram-renderer
RUN pip install --no-cache-dir -e /shared/diagram-renderer

COPY services/core/agent-layer/owner-agent/requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt && rm requirements.txt

COPY libs /app/libs
COPY services/core/shared /app/shared
COPY services/core/agent-layer/shared-integration /app/shared-integration
COPY services/core/agent-layer/owner-agent/app /app/app

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8201"]
