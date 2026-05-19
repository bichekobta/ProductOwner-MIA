#!/bin/bash
# ============================================================================
# GitHub MCP - Ejemplos con curl
# ============================================================================
# 
# Este script contiene ejemplos prácticos para usar el GitHub MCP
# desde la línea de comandos con curl.
#
# Requisitos:
# - curl instalado
# - jq instalado (para formatear JSON)
# - MCP Hub corriendo en localhost:8001
# - GITHUB_TOKEN configurado
#
# Uso:
#   # Ejecutar función individual:
#   source github_mcp_curl_examples.sh
#   crear_repositorio
#
#   # O ejecutar todo el flujo:
#   bash github_mcp_curl_examples.sh
# ============================================================================

set -e  # Salir si hay error

# Colores para output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuración
MCP_HUB_URL="http://localhost:8001"
GITHUB_USER="tu-usuario"  # ⚠️ CAMBIAR POR TU USUARIO
REPO_NAME="demo-mcp-project"

# ============================================================================
# Funciones Helper
# ============================================================================

print_header() {
    echo ""
    echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo -e "${BLUE}$1${NC}"
    echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
}

print_success() {
    echo -e "${GREEN}✅ $1${NC}"
}

print_error() {
    echo -e "${RED}❌ $1${NC}"
}

print_info() {
    echo -e "${YELLOW}ℹ️  $1${NC}"
}

call_mcp_tool() {
    local tool_name=$1
    local arguments=$2
    
    print_info "Llamando herramienta: $tool_name"
    
    curl -s -X POST "$MCP_HUB_URL/mcp/tools/call" \
        -H "Content-Type: application/json" \
        -d "{\"name\": \"$tool_name\", \"arguments\": $arguments}" \
        | jq '.'
}

# ============================================================================
# 0. Health Check
# ============================================================================

verificar_conexion() {
    print_header "🔍 Verificando Conexión con MCP Hub"
    
    health=$(curl -s "$MCP_HUB_URL/health" | jq '.')
    
    if [ $? -eq 0 ]; then
        print_success "MCP Hub está funcionando"
        echo "$health" | jq '{status, version, plugins, tools}'
    else
        print_error "No se pudo conectar al MCP Hub"
        print_info "Verifica que los contenedores estén corriendo: docker compose ps"
        exit 1
    fi
}

# ============================================================================
# 1. Obtener información del usuario autenticado
# ============================================================================

obtener_usuario() {
    print_header "👤 Obtener Usuario Autenticado"
    
    call_mcp_tool "get_me" "{}"
}

# ============================================================================
# 2. Crear Repositorio
# ============================================================================

crear_repositorio() {
    print_header "📦 Crear Repositorio"
    
    local args=$(cat <<EOF
{
    "name": "$REPO_NAME",
    "description": "Proyecto demo creado con GitHub MCP",
    "private": false,
    "auto_init": true,
    "gitignore_template": "Node",
    "license_template": "mit"
}
EOF
)
    
    call_mcp_tool "create_repository" "$args"
    
    print_success "Repositorio creado: https://github.com/$GITHUB_USER/$REPO_NAME"
    sleep 2
}

# ============================================================================
# 3. Subir un archivo individual
# ============================================================================

subir_archivo_individual() {
    print_header "📄 Subir Archivo Individual"
    
    # Crear contenido de package.json
    local package_json=$(cat <<'EOF'
{
  "name": "demo-mcp-project",
  "version": "1.0.0",
  "description": "Demo project created with GitHub MCP",
  "main": "index.js",
  "scripts": {
    "start": "node index.js",
    "test": "echo \"Error: no test specified\" && exit 1"
  },
  "keywords": ["demo", "github", "mcp"],
  "author": "IA-Factory",
  "license": "MIT"
}
EOF
)
    
    # Escapar comillas y newlines para JSON
    local escaped_content=$(echo "$package_json" | jq -Rs .)
    
    local args=$(cat <<EOF
{
    "owner": "$GITHUB_USER",
    "repo": "$REPO_NAME",
    "path": "package.json",
    "content": $escaped_content,
    "message": "feat: agregar package.json",
    "branch": "main"
}
EOF
)
    
    call_mcp_tool "create_or_update_file" "$args"
    
    print_success "Archivo package.json subido"
    sleep 1
}

# ============================================================================
# 4. Subir múltiples archivos (push_files)
# ============================================================================

subir_multiples_archivos() {
    print_header "📁 Subir Múltiples Archivos"
    
    # Crear archivos
    local index_js='console.log("Hello from GitHub MCP!");\n\nconst PORT = process.env.PORT || 3000;\nconsole.log(`Server would run on port ${PORT}`);'
    local readme='# Demo MCP Project\n\nThis project was created using GitHub MCP.\n\n## Features\n\n- Created via API\n- Multiple files uploaded\n- Automated workflow\n\n## License\n\nMIT'
    
    local args=$(cat <<EOF
{
    "owner": "$GITHUB_USER",
    "repo": "$REPO_NAME",
    "branch": "main",
    "message": "feat: agregar archivos iniciales del proyecto\n\n- index.js con código básico\n- README actualizado con información",
    "files": [
        {
            "path": "index.js",
            "content": "$index_js"
        },
        {
            "path": "README.md",
            "content": "$readme"
        }
    ]
}
EOF
)
    
    call_mcp_tool "push_files" "$args"
    
    print_success "Múltiples archivos subidos"
    sleep 2
}

# ============================================================================
# 5. Crear Branch
# ============================================================================

crear_branch() {
    print_header "🌿 Crear Branch de Desarrollo"
    
    local args=$(cat <<EOF
{
    "owner": "$GITHUB_USER",
    "repo": "$REPO_NAME",
    "branch": "develop",
    "from_branch": "main"
}
EOF
)
    
    call_mcp_tool "create_branch" "$args"
    
    print_success "Branch 'develop' creada"
    sleep 1
}

# ============================================================================
# 6. Listar Branches
# ============================================================================

listar_branches() {
    print_header "📋 Listar Branches"
    
    local args=$(cat <<EOF
{
    "owner": "$GITHUB_USER",
    "repo": "$REPO_NAME"
}
EOF
)
    
    call_mcp_tool "list_branches" "$args"
}

# ============================================================================
# 7. Crear Issue
# ============================================================================

crear_issue() {
    print_header "🐛 Crear Issue"
    
    local args=$(cat <<EOF
{
    "owner": "$GITHUB_USER",
    "repo": "$REPO_NAME",
    "title": "Implementar funcionalidad principal",
    "body": "## Descripción\\n\\nAgregar la funcionalidad principal de la aplicación.\\n\\n## Tareas\\n\\n- [ ] Diseñar arquitectura\\n- [ ] Implementar lógica\\n- [ ] Agregar tests\\n- [ ] Documentar",
    "labels": ["enhancement", "high-priority"]
}
EOF
)
    
    call_mcp_tool "create_issue" "$args"
    
    print_success "Issue creado"
    sleep 1
}

# ============================================================================
# 8. Listar Issues
# ============================================================================

listar_issues() {
    print_header "📋 Listar Issues"
    
    local args=$(cat <<EOF
{
    "owner": "$GITHUB_USER",
    "repo": "$REPO_NAME",
    "state": "all",
    "per_page": 10
}
EOF
)
    
    call_mcp_tool "list_issues" "$args"
}

# ============================================================================
# 9. Crear Pull Request
# ============================================================================

crear_pull_request() {
    print_header "🔀 Crear Pull Request"
    
    # Primero hacer un cambio en develop
    print_info "Agregando cambio en branch develop..."
    
    local config_content='module.exports = {\n  env: process.env.NODE_ENV || "development",\n  debug: true\n};'
    
    local file_args=$(cat <<EOF
{
    "owner": "$GITHUB_USER",
    "repo": "$REPO_NAME",
    "path": "config.js",
    "content": "$config_content",
    "message": "feat: agregar archivo de configuración",
    "branch": "develop"
}
EOF
)
    
    call_mcp_tool "create_or_update_file" "$file_args"
    
    sleep 2
    
    # Ahora crear el PR
    print_info "Creando Pull Request..."
    
    local pr_args=$(cat <<EOF
{
    "owner": "$GITHUB_USER",
    "repo": "$REPO_NAME",
    "title": "feat: Agregar configuración de la aplicación",
    "body": "## Cambios\\n\\n- ✅ Archivo config.js agregado\\n- ✅ Soporte para NODE_ENV\\n\\n## Testing\\n\\n- [x] Configuración carga correctamente\\n- [x] Variables de entorno funcionan",
    "head": "develop",
    "base": "main"
}
EOF
)
    
    call_mcp_tool "create_pull_request" "$pr_args"
    
    print_success "Pull Request creado"
    print_info "Visita: https://github.com/$GITHUB_USER/$REPO_NAME/pulls"
}

# ============================================================================
# 10. Buscar Repositorios
# ============================================================================

buscar_repositorios() {
    print_header "🔍 Buscar Repositorios"
    
    local args=$(cat <<EOF
{
    "query": "user:$GITHUB_USER",
    "max_results": 5
}
EOF
)
    
    call_mcp_tool "search_repositories" "$args"
}

# ============================================================================
# 11. Listar Commits
# ============================================================================

listar_commits() {
    print_header "📝 Listar Commits"
    
    local args=$(cat <<EOF
{
    "owner": "$GITHUB_USER",
    "repo": "$REPO_NAME",
    "sha": "main",
    "per_page": 5
}
EOF
)
    
    call_mcp_tool "list_commits" "$args"
}

# ============================================================================
# 12. Obtener Contenido de Archivo
# ============================================================================

obtener_contenido_archivo() {
    print_header "📖 Obtener Contenido de Archivo"
    
    local args=$(cat <<EOF
{
    "owner": "$GITHUB_USER",
    "repo": "$REPO_NAME",
    "path": "package.json",
    "branch": "main"
}
EOF
)
    
    call_mcp_tool "get_file_contents" "$args"
}

# ============================================================================
# FLUJO COMPLETO
# ============================================================================

ejecutar_flujo_completo() {
    print_header "🚀 Ejecutando Flujo Completo de Creación de Proyecto"
    
    echo ""
    print_info "Este script va a:"
    echo "  1. Verificar conexión con MCP Hub"
    echo "  2. Obtener información del usuario de GitHub"
    echo "  3. Crear un repositorio nuevo"
    echo "  4. Subir archivos (package.json, index.js, README)"
    echo "  5. Crear branch 'develop'"
    echo "  6. Crear un issue"
    echo "  7. Crear un Pull Request"
    echo ""
    
    read -p "¿Continuar? (y/n) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        print_info "Operación cancelada"
        exit 0
    fi
    
    # Ejecutar pasos
    verificar_conexion
    obtener_usuario
    crear_repositorio
    subir_archivo_individual
    subir_multiples_archivos
    crear_branch
    listar_branches
    crear_issue
    crear_pull_request
    
    # Resumen
    print_header "🎉 ¡Flujo Completado Exitosamente!"
    
    echo ""
    print_success "Repositorio creado: https://github.com/$GITHUB_USER/$REPO_NAME"
    print_success "Archivos subidos: package.json, index.js, README.md, config.js"
    print_success "Branches: main, develop"
    print_success "Pull Request creado y listo para review"
    echo ""
    
    print_info "Próximos pasos:"
    echo "  1. Visitar el repositorio en GitHub"
    echo "  2. Revisar el Pull Request"
    echo "  3. Clonar el repositorio: git clone https://github.com/$GITHUB_USER/$REPO_NAME.git"
    echo ""
}

# ============================================================================
# Menú Interactivo
# ============================================================================

mostrar_menu() {
    clear
    print_header "🛠️  GitHub MCP - Menú de Ejemplos"
    
    echo ""
    echo "Selecciona una opción:"
    echo ""
    echo "  0. Verificar Conexión"
    echo "  1. Obtener Usuario Autenticado"
    echo "  2. Crear Repositorio"
    echo "  3. Subir Archivo Individual"
    echo "  4. Subir Múltiples Archivos"
    echo "  5. Crear Branch"
    echo "  6. Listar Branches"
    echo "  7. Crear Issue"
    echo "  8. Listar Issues"
    echo "  9. Crear Pull Request"
    echo " 10. Buscar Repositorios"
    echo " 11. Listar Commits"
    echo " 12. Obtener Contenido de Archivo"
    echo ""
    echo " 99. Ejecutar Flujo Completo"
    echo "  q. Salir"
    echo ""
    
    read -p "Opción: " opcion
    
    case $opcion in
        0) verificar_conexion ;;
        1) obtener_usuario ;;
        2) crear_repositorio ;;
        3) subir_archivo_individual ;;
        4) subir_multiples_archivos ;;
        5) crear_branch ;;
        6) listar_branches ;;
        7) crear_issue ;;
        8) listar_issues ;;
        9) crear_pull_request ;;
        10) buscar_repositorios ;;
        11) listar_commits ;;
        12) obtener_contenido_archivo ;;
        99) ejecutar_flujo_completo ;;
        q|Q) print_info "¡Hasta luego!"; exit 0 ;;
        *) print_error "Opción inválida" ;;
    esac
    
    echo ""
    read -p "Presiona Enter para continuar..."
    mostrar_menu
}

# ============================================================================
# Main
# ============================================================================

main() {
    # Verificar dependencias
    if ! command -v curl &> /dev/null; then
        print_error "curl no está instalado"
        exit 1
    fi
    
    if ! command -v jq &> /dev/null; then
        print_error "jq no está instalado (opcional pero recomendado)"
        print_info "Instalar con: sudo apt install jq  # o  brew install jq"
    fi
    
    # Verificar GITHUB_USER
    if [ "$GITHUB_USER" == "tu-usuario" ]; then
        print_error "Por favor actualiza GITHUB_USER en el script con tu usuario de GitHub"
        exit 1
    fi
    
    # Si se pasa argumento, ejecutar función específica
    if [ $# -eq 1 ]; then
        case $1 in
            "check") verificar_conexion ;;
            "user") obtener_usuario ;;
            "create") crear_repositorio ;;
            "full") ejecutar_flujo_completo ;;
            *)
                print_error "Comando desconocido: $1"
                echo ""
                echo "Comandos disponibles:"
                echo "  check  - Verificar conexión"
                echo "  user   - Obtener usuario"
                echo "  create - Crear repositorio"
                echo "  full   - Flujo completo"
                ;;
        esac
    else
        # Mostrar menú interactivo
        mostrar_menu
    fi
}

# Ejecutar si se llama directamente
if [ "${BASH_SOURCE[0]}" == "${0}" ]; then
    main "$@"
fi

