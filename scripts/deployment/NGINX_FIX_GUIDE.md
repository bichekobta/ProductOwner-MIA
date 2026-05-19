# 🔧 Guía para Aplicar Fix de Nginx en Producción

## Problema
Error 413 "Request Entity Too Large" al subir archivos adjuntos en `https://aifactory.api-ux.com`

## Solución
Aumentar el límite `client_max_body_size` de 50MB a 500MB en nginx de producción.

---

## 🚀 Opción 1: Script Automatizado (Recomendado)

### Paso 1: Conectarte al servidor de producción
```bash
ssh usuario@servidor-produccion
# O la forma que uses para conectarte
```

### Paso 2: Copiar el script al servidor
Desde tu máquina local:
```bash
scp scripts/deployment/apply_nginx_fix.sh usuario@servidor:/tmp/
```

### Paso 3: Ejecutar el script
En el servidor:
```bash
# Dar permisos de ejecución
chmod +x /tmp/apply_nginx_fix.sh

# Ejecutar (detecta automáticamente el archivo de nginx)
sudo bash /tmp/apply_nginx_fix.sh

# O si sabes la ruta exacta:
sudo bash /tmp/apply_nginx_fix.sh /etc/nginx/sites-available/aifactory.api-ux.com
```

---

## 📝 Opción 2: Actualización Manual

### Paso 1: Conectarte al servidor
```bash
ssh usuario@servidor-produccion
```

### Paso 2: Encontrar el archivo de configuración
```bash
# Buscar archivos de configuración
sudo find /etc/nginx -name "*.conf" | grep -E "(nginx|aifactory|default)"

# Los más comunes son:
# - /etc/nginx/nginx.conf
# - /etc/nginx/sites-available/default
# - /etc/nginx/sites-available/aifactory.api-ux.com
```

### Paso 3: Hacer backup
```bash
sudo cp /etc/nginx/nginx.conf /etc/nginx/nginx.conf.backup.$(date +%Y%m%d)
# O el archivo que corresponda
```

### Paso 4: Editar el archivo
```bash
sudo nano /etc/nginx/nginx.conf
# O el archivo que corresponda
```

### Paso 5: Buscar y cambiar estas líneas

**A) En el bloque `http {` (al inicio del archivo):**
```nginx
http {
  sendfile on;
  client_max_body_size 500m;  # ← Cambiar de 50m a 500m
  keepalive_timeout 65;
  ...
}
```

**B) En el bloque `location /v1/ {` (si existe):**
```nginx
location /v1/ {
  client_max_body_size 500m;  # ← Agregar esta línea si no existe
  proxy_pass http://api/v1/;
  ...
}
```

### Paso 6: Guardar y validar
```bash
# Validar la configuración
sudo nginx -t

# Si es válida, recargar nginx
sudo systemctl reload nginx
# O
sudo service nginx reload
```

---

## 🔍 Verificación

### Verificar que el cambio se aplicó:
```bash
# Ver el límite actual
sudo grep "client_max_body_size" /etc/nginx/nginx.conf

# Debe mostrar:
# client_max_body_size 500m;
```

### Probar subiendo un archivo:
1. Ve a `https://aifactory.api-ux.com`
2. Intenta subir un archivo adjunto en el chat
3. Ya no debería dar error 413

---

## 🆘 Si algo sale mal

### Restaurar el backup:
```bash
# Encontrar el backup más reciente
ls -lt /etc/nginx/*.backup*

# Restaurar
sudo cp /etc/nginx/nginx.conf.backup.YYYYMMDD /etc/nginx/nginx.conf

# Validar y recargar
sudo nginx -t && sudo systemctl reload nginx
```

### Ver logs de error:
```bash
sudo tail -f /var/log/nginx/error.log
```

---

## 📋 Checklist

- [ ] Backup creado
- [ ] Límite global actualizado a 500MB
- [ ] Límite en location /v1/ actualizado a 500MB
- [ ] Configuración validada (`nginx -t`)
- [ ] Nginx recargado
- [ ] Prueba de subida de archivo exitosa

---

## 💡 Notas

- El cambio es inmediato después de recargar nginx
- No requiere reiniciar el servidor
- El backup se guarda automáticamente con timestamp
- Si hay múltiples archivos de configuración, actualiza todos los que tengan `location /v1/`

