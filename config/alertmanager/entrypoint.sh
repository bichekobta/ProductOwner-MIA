#!/bin/sh
# Script de entrada para Alertmanager que interpola variables de ambiente

set -e

# Crear un archivo temporal con las variables interpoladas
# Usar sed para reemplazar ${VAR} con valores del ambiente
sed \
  -e "s|\${ALERT_EMAIL_TO}|${ALERT_EMAIL_TO}|g" \
  -e "s|\${SMTP_HOST}|${SMTP_HOST}|g" \
  -e "s|\${SMTP_PORT}|${SMTP_PORT}|g" \
  -e "s|\${SMTP_USER}|${SMTP_USER}|g" \
  -e "s|\${SMTP_PASSWORD}|${SMTP_PASSWORD}|g" \
  -e "s|\${SMTP_FROM}|${SMTP_FROM}|g" \
  /etc/alertmanager/alertmanager.yml.template > /tmp/alertmanager.yml

# Verificar que el archivo se creó correctamente
if [ ! -f /tmp/alertmanager.yml ]; then
  echo "Error: No se pudo crear /tmp/alertmanager.yml"
  exit 1
fi

# Mostrar el archivo para debugging
echo "=== Configuración de Alertmanager ==="
cat /tmp/alertmanager.yml | grep -A 3 "email_configs"
echo ""

# Ejecutar Alertmanager con el archivo interpolado
exec /bin/alertmanager "$@"
