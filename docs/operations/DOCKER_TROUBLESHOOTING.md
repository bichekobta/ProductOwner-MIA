# 🔧 Solución de Problemas - Docker Desktop

## ❌ Error: "failed to connect to the docker API"

Este error significa que Docker Desktop no está corriendo o no se puede conectar.

## ✅ Solución Paso a Paso

### Paso 1: Verificar que Docker Desktop está instalado

1. Busca "Docker Desktop" en el menú de inicio de Windows
2. Si no lo encuentras, descárgalo de: https://www.docker.com/products/docker-desktop/

### Paso 2: Iniciar Docker Desktop

1. Abre Docker Desktop desde el menú de inicio
2. Espera a que aparezca el ícono de Docker en la bandeja del sistema (abajo a la derecha)
3. El ícono debe estar **verde** (no gris ni amarillo)

### Paso 3: Verificar que Docker está corriendo

Abre PowerShell y ejecuta:

```powershell
docker ps
```

**Si funciona:** Verás una lista de contenedores (puede estar vacía, eso está bien)

**Si NO funciona:** Verás un error como:
```
error during connect: Get "http://%2F%2F.%2Fpipe%2FdockerDesktopLinuxEngine/v1.51/..."
```

### Paso 4: Si Docker Desktop no inicia

#### Opción A: Reiniciar Docker Desktop
1. Cierra Docker Desktop completamente (click derecho en el ícono → Quit)
2. Espera 10 segundos
3. Abre Docker Desktop de nuevo
4. Espera 1-2 minutos a que inicie completamente

#### Opción B: Reiniciar el servicio de Docker
1. Abre PowerShell como Administrador
2. Ejecuta:
```powershell
Restart-Service -Name "com.docker.service" -ErrorAction SilentlyContinue
```

#### Opción C: Reiniciar Windows
A veces Docker Desktop necesita un reinicio completo del sistema.

### Paso 5: Verificar configuración de Docker Desktop

1. Abre Docker Desktop
2. Ve a Settings (⚙️) → General
3. Asegúrate de que:
   - ✅ "Start Docker Desktop when you log in" esté marcado (opcional)
   - ✅ "Use the WSL 2 based engine" esté marcado (si tienes WSL 2)
   - ✅ "Use Docker Compose V2" esté marcado

### Paso 6: Verificar recursos de Docker

1. Ve a Settings → Resources
2. Asegúrate de que Docker tenga:
   - Al menos 2 GB de RAM asignados
   - Al menos 1 CPU asignado

## 🔍 Diagnóstico Rápido

Ejecuta estos comandos en PowerShell para diagnosticar:

```powershell
# 1. Verificar si Docker Desktop está corriendo
Get-Process "Docker Desktop" -ErrorAction SilentlyContinue

# 2. Verificar si el servicio de Docker está corriendo
Get-Service | Where-Object {$_.Name -like "*docker*"}

# 3. Intentar conectar a Docker
docker version

# 4. Ver información del sistema Docker
docker info
```

## 🚨 Problemas Comunes

### Problema 1: "Docker Desktop is starting..."

**Solución:** Espera 2-3 minutos. Docker Desktop tarda en iniciar completamente.

### Problema 2: "WSL 2 installation is incomplete"

**Solución:**
1. Instala WSL 2: https://docs.microsoft.com/en-us/windows/wsl/install
2. O desactiva WSL 2 en Docker Desktop Settings → General

### Problema 3: "Hyper-V is not enabled"

**Solución:**
1. Abre PowerShell como Administrador
2. Ejecuta: `Enable-WindowsOptionalFeature -Online -FeatureName Microsoft-Hyper-V -All`
3. Reinicia Windows

### Problema 4: Docker Desktop se cierra solo

**Solución:**
1. Revisa los logs: `%LOCALAPPDATA%\Docker\log.txt`
2. Verifica que tienes suficiente RAM/CPU disponible
3. Cierra otras aplicaciones pesadas

## ✅ Verificación Final

Una vez que Docker Desktop esté corriendo, ejecuta:

```powershell
# Debe funcionar sin errores
docker ps

# Debe mostrar la versión
docker --version

# Debe mostrar información del sistema
docker info
```

Si todos estos comandos funcionan, Docker está listo para usar.

## 📞 Siguiente Paso

Una vez que Docker Desktop esté corriendo, puedes levantar el stack de observabilidad:

```powershell
cd "I:\Mi unidad\AIFact_Repo\ai-factory"
docker-compose -f docker-compose.yml -f docker-compose.observability.yml --profile observability-full up -d
```
