FROM prom/alertmanager:v0.26.0

# Copiar entrypoint script
COPY --chmod=755 config/alertmanager/entrypoint.sh /usr/local/bin/entrypoint.sh

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["--config.file=/tmp/alertmanager.yml", "--storage.path=/alertmanager"]
