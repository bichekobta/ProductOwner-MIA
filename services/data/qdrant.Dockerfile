FROM qdrant/qdrant:v1.12.5

# Install curl for healthcheck
USER root
RUN apt-get update && apt-get install -y curl && rm -rf /var/lib/apt/lists/*

# Expose ports
EXPOSE 6333 6334

# Default command (inherited from base image)
