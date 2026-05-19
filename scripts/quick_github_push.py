#!/usr/bin/env python3
"""
Script rápido para subir workspace a GitHub usando vault para credenciales.
"""
import os
import sys
import json
import requests
from pathlib import Path

# Cambiar este PROJECT_ID por el de tu proyecto actual
PROJECT_ID = "b20c8cfb-240d-4fb7-9c0c-ea7f0e9f062f"  # Cattle Management System
VAULT_URL = "http://credentials-vault-service:8210"
MCP_HUB_URL = "http://mcp-hub:8001"

def get_github_credentials():
    """Obtiene credenciales de GitHub del vault."""
    try:
        response = requests.get(
            f"{VAULT_URL}/v1/mcp/resolve",
            params={"type": "github"},
            timeout=10
        )
        if response.status_code == 200:
            creds = response.json()
            return creds
        else:
            print(f"❌ Error obteniendo credenciales: {response.status_code}")
            return None
    except Exception as e:
        print(f"❌ Error conectando al vault: {e}")
        return None

def get_github_username(token):
    """Obtiene el username de GitHub usando el token."""
    try:
        response = requests.get(
            "https://api.github.com/user",
            headers={
                "Authorization": f"token {token}",
                "Accept": "application/vnd.github.v3+json"
            },
            timeout=10
        )
        if response.status_code == 200:
            return response.json().get("login")
        return None
    except:
        return None

def collect_files(workspace_path):
    """Recolecta archivos del workspace."""
    files = []
    exclude = {'__pycache__', '.git', 'node_modules', '.artifacts', '.next', 'dist', 'build'}
    
    for item in Path(workspace_path).rglob('*'):
        if item.is_file():
            if any(ex in item.parts for ex in exclude):
                continue
            try:
                rel_path = item.relative_to(workspace_path)
                content = item.read_text(encoding='utf-8')
                files.append({"path": str(rel_path), "content": content})
                print(f"  ✓ {rel_path}")
            except:
                pass
    return files

def create_repo(token, owner, repo_name):
    """Crea el repositorio en GitHub."""
    headers = {
        "Authorization": f"token {token}",
        "Accept": "application/vnd.github.v3+json"
    }
    data = {
        "name": repo_name,
        "description": f"Cattle Management System - Sistema de gestión de ganado generado por AI Factory",
        "private": False,
        "auto_init": True
    }
    
    try:
        response = requests.post(
            "https://api.github.com/user/repos",
            headers=headers,
            json=data,
            timeout=30
        )
        if response.status_code in [201, 422]:  # 422 = ya existe
            return True
        print(f"⚠️  Status: {response.status_code}")
        return False
    except Exception as e:
        print(f"⚠️  {e}")
        return False

def push_via_api(token, owner, repo_name, files):
    """Sube archivos usando la API REST de GitHub."""
    import base64
    
    headers = {
        "Authorization": f"token {token}",
        "Accept": "application/vnd.github.v3+json"
    }
    base_url = f"https://api.github.com/repos/{owner}/{repo_name}"
    
    try:
        # 1. Obtener referencia de main
        print("  📍 Obteniendo referencia de branch main...")
        ref_resp = requests.get(f"{base_url}/git/refs/heads/main", headers=headers, timeout=30)
        
        if ref_resp.status_code == 200:
            ref_data = ref_resp.json()
            base_commit_sha = ref_data["object"]["sha"]
            print(f"  ✓ Commit base: {base_commit_sha[:8]}")
            
            # Obtener tree del commit base
            commit_resp = requests.get(f"{base_url}/git/commits/{base_commit_sha}", headers=headers, timeout=30)
            base_tree_sha = commit_resp.json()["tree"]["sha"]
        else:
            # Main no existe, crear desde cero
            print("  ℹ️  Branch main no existe, creando desde cero...")
            base_commit_sha = None
            base_tree_sha = None
        
        # 2. Crear blobs para cada archivo
        print(f"  📦 Creando {len(files)} blobs...")
        tree_items = []
        
        for i, file in enumerate(files, 1):
            content_b64 = base64.b64encode(file["content"].encode("utf-8")).decode("utf-8")
            blob_data = {
                "content": content_b64,
                "encoding": "base64"
            }
            
            blob_resp = requests.post(f"{base_url}/git/blobs", json=blob_data, headers=headers, timeout=30)
            if blob_resp.status_code != 201:
                print(f"    ❌ Error creando blob para {file['path']}: {blob_resp.status_code}")
                continue
            
            blob_sha = blob_resp.json()["sha"]
            tree_items.append({
                "path": file["path"],
                "mode": "100644",
                "type": "blob",
                "sha": blob_sha
            })
            
            if i % 5 == 0 or i == len(files):
                print(f"    ✓ {i}/{len(files)} blobs creados")
        
        # 3. Crear tree
        print("  🌳 Creando tree...")
        tree_data = {"tree": tree_items}
        if base_tree_sha:
            tree_data["base_tree"] = base_tree_sha
        
        tree_resp = requests.post(f"{base_url}/git/trees", json=tree_data, headers=headers, timeout=30)
        if tree_resp.status_code != 201:
            print(f"  ❌ Error creando tree: {tree_resp.status_code} - {tree_resp.text[:200]}")
            return False
        
        tree_sha = tree_resp.json()["sha"]
        print(f"  ✓ Tree creado: {tree_sha[:8]}")
        
        # 4. Crear commit
        print("  📝 Creando commit...")
        commit_data = {
            "message": "Cattle Management System - Generado por AI Factory\n\nSistema completo de gestión de ganado con backend FastAPI y frontend Angular",
            "tree": tree_sha
        }
        if base_commit_sha:
            commit_data["parents"] = [base_commit_sha]
        
        commit_resp = requests.post(f"{base_url}/git/commits", json=commit_data, headers=headers, timeout=30)
        if commit_resp.status_code != 201:
            print(f"  ❌ Error creando commit: {commit_resp.status_code} - {commit_resp.text[:200]}")
            return False
        
        commit_sha = commit_resp.json()["sha"]
        print(f"  ✓ Commit creado: {commit_sha[:8]}")
        
        # 5. Actualizar referencia de main
        print("  🔄 Actualizando branch main...")
        if base_commit_sha:
            # Actualizar referencia existente
            ref_update_data = {"sha": commit_sha, "force": False}
            ref_update_resp = requests.patch(f"{base_url}/git/refs/heads/main", json=ref_update_data, headers=headers, timeout=30)
            
            if ref_update_resp.status_code != 200:
                print(f"  ❌ Error actualizando referencia: {ref_update_resp.status_code} - {ref_update_resp.text[:200]}")
                return False
        else:
            # Crear referencia nueva
            ref_create_data = {"ref": "refs/heads/main", "sha": commit_sha}
            ref_create_resp = requests.post(f"{base_url}/git/refs", json=ref_create_data, headers=headers, timeout=30)
            
            if ref_create_resp.status_code != 201:
                print(f"  ❌ Error creando referencia: {ref_create_resp.status_code} - {ref_create_resp.text[:200]}")
                return False
        
        print("  ✓ Branch main actualizado")
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    print("=" * 80)
    print("🚀 SUBIENDO WORKSPACE A GITHUB")
    print("=" * 80)
    print(f"Project ID: {PROJECT_ID}")
    print()
    
    # 1. Obtener credenciales
    print("🔑 Obteniendo credenciales del vault...")
    creds = get_github_credentials()
    if not creds:
        print("❌ No se pudieron obtener credenciales")
        return False
    
    token = creds.get("personal_token") or creds.get("api_token")
    if not token:
        print("❌ Token no encontrado en credenciales")
        return False
    
    print("✅ Token obtenido")
    
    # 2. Obtener username
    print("\n👤 Obteniendo GitHub username...")
    username = creds.get("username") or get_github_username(token)
    if not username:
        print("❌ No se pudo obtener username")
        return False
    
    print(f"✅ Username: {username}")
    
    # 3. Recolectar archivos
    workspace_path = f"/workspace/{PROJECT_ID}"
    print(f"\n📦 Recolectando archivos de: {workspace_path}")
    
    if not os.path.exists(workspace_path):
        print(f"❌ Workspace no encontrado")
        return False
    
    files = collect_files(workspace_path)
    print(f"\n✅ {len(files)} archivos recolectados")
    
    if not files:
        print("❌ No hay archivos para subir")
        return False
    
    # 4. Crear repositorio
    repo_name = "cattle-management-system"
    print(f"\n🛠️  Creando repositorio: {username}/{repo_name}")
    
    if not create_repo(token, username, repo_name):
        print("❌ Error creando repositorio")
        return False
    
    print("✅ Repositorio listo")
    
    # 5. Push via GitHub API
    print(f"\n⬆️  Subiendo {len(files)} archivos...")
    
    if not push_via_api(token, username, repo_name, files):
        print("❌ Error en push")
        return False
    
    # 6. Éxito
    print("\n" + "=" * 80)
    print("✅ CÓDIGO SUBIDO EXITOSAMENTE")
    print(f"🔗 https://github.com/{username}/{repo_name}")
    print("=" * 80)
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
