"use client";

import { useState, useEffect, useMemo } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useCredentialsStore, type MCPCredential } from "@/store/credentials-store";
import { 
  Key, 
  Plus, 
  Trash2, 
  Check, 
  X,
  ExternalLink,
  Shield,
  AlertCircle
} from "lucide-react";
import { 
  Card, 
  CardContent, 
  CardDescription, 
  CardHeader, 
  CardTitle 
} from "@/components/ui/card";
// Select component not available yet - using Input for now

export default function IntegrationsPage() {
  const { 
    mcpCredentials,
    addMCPCredential,
    deleteMCPCredential,
    fetchCredentials,
    isLoading,
    error,
  } = useCredentialsStore();

  // MCP State
  const [showMCPForm, setShowMCPForm] = useState(false);
  const [mcpName, setMcpName] = useState("");
  const [mcpType, setMcpType] = useState<MCPCredential['type']>('github');
  
  // Campos específicos por tipo de MCP
  const [mcpToken, setMcpToken] = useState("");
  const [mcpUsername, setMcpUsername] = useState("");
  const [mcpUrl, setMcpUrl] = useState("");
  const [mcpApiToken, setMcpApiToken] = useState("");
  
  // Campos adicionales para GitHub
  const [mcpOrg, setMcpOrg] = useState("");
  const [mcpAutoCreateRepo, setMcpAutoCreateRepo] = useState(true);
  const [mcpRepoVisibility, setMcpRepoVisibility] = useState<'public' | 'private'>('private');

  // 🔥 Fetch credentials from Vault on mount
  useEffect(() => {
    fetchCredentials();
  }, [fetchCredentials]);

  // Obtener tipos de MCP disponibles (excluyendo los que ya están creados)
  const availableMCPTypes = useMemo(() => {
    const allTypes: Array<{ value: MCPCredential['type']; label: string }> = [
      { value: 'github', label: 'GitHub' },
      { value: 'jira', label: 'Jira' },
      { value: 'confluence', label: 'Confluence' },
    ];

    // Obtener los tipos que ya están creados y activos
    const createdTypes = new Set(
      mcpCredentials
        .filter(c => c.is_active !== false)
        .map(c => c.type)
    );

    // Filtrar los tipos que ya están creados
    return allTypes.filter(type => !createdTypes.has(type.value));
  }, [mcpCredentials]);

  // Asegurar que el tipo seleccionado esté disponible
  useEffect(() => {
    if (availableMCPTypes.length > 0 && !availableMCPTypes.some(t => t.value === mcpType)) {
      // Si el tipo actual no está disponible, cambiar al primero disponible
      setMcpType(availableMCPTypes[0].value);
    }
  }, [availableMCPTypes, mcpType]);

  // Reset form when type changes
  useEffect(() => {
    setMcpToken("");
    setMcpUsername("");
    setMcpUrl("");
    setMcpApiToken("");
    setMcpOrg("");
    setMcpAutoCreateRepo(true);
    setMcpRepoVisibility('private');
  }, [mcpType]);

  const handleSaveMCP = async () => {
    if (!mcpName) {
      alert("❌ El nombre es obligatorio");
      return;
    }

    // Validación específica por tipo de MCP
    let credentials: any = {};
    
    if (mcpType === 'github') {
      if (!mcpToken || !mcpUsername) {
        alert("❌ Token y username son obligatorios para GitHub");
        return;
      }
      credentials = {
        token: mcpToken,
        username: mcpUsername,
        defaultOrg: mcpOrg || undefined,
        autoCreateRepo: mcpAutoCreateRepo,
        repoVisibility: mcpRepoVisibility,
        enableIssues: true,
        enableProjects: true,
      };
    } else if (mcpType === 'jira') {
      if (!mcpUrl || !mcpUsername || !mcpApiToken) {
        alert("❌ URL, username y API token son obligatorios para Jira");
        return;
      }
      credentials = {
        url: mcpUrl,
        username: mcpUsername,
        api_token: mcpApiToken,
      };
    } else if (mcpType === 'confluence') {
      if (!mcpUrl || !mcpUsername || !mcpApiToken) {
        alert("❌ URL, username y API token son obligatorios para Confluence");
        return;
      }
      credentials = {
        url: mcpUrl,
        username: mcpUsername,
        api_token: mcpApiToken,
        // space_key se generará automáticamente cuando se cree el proyecto
      };
    }

    try {
      await addMCPCredential({
        name: mcpName,
        type: mcpType,
        credentials,
        is_active: true,
      });

      // Reset form
      setMcpName("");
      setMcpType('github');
      setMcpToken("");
      setMcpUsername("");
      setMcpUrl("");
      setMcpApiToken("");
      setMcpOrg("");
      setMcpAutoCreateRepo(true);
      setMcpRepoVisibility('private');
      setShowMCPForm(false);

      alert(`✅ Credencial "${mcpName}" guardada en Vault 🔐`);
    } catch (error) {
      alert(`❌ Error al guardar: ${error instanceof Error ? error.message : 'Unknown error'}`);
      // Limpiar tokens sensibles en caso de error
      setMcpToken("");
      setMcpApiToken("");
    }
  };

  return (
    <div className="w-full h-full overflow-auto">
      <div className="p-6 space-y-6 max-w-7xl mx-auto">
        <div className="flex items-center gap-3 mb-6">
          <Shield className="h-8 w-8 text-primary" />
          <div>
            <h1 className="text-2xl font-bold text-foreground">Integraciones</h1>
            <p className="text-sm text-muted-foreground">
              Gestiona tus credenciales para GitHub, Jira y Confluence
            </p>
          </div>
        </div>

        {/* 🔐 Información de Seguridad (Vault) */}
        <Card className="mb-6 border-green-500/50 bg-green-500/10">
          <CardContent className="pt-6">
            <div className="flex items-start gap-3">
              <Shield className="h-5 w-5 text-green-500 shrink-0 mt-0.5" />
              <div className="text-sm">
                <p className="font-medium text-green-700 dark:text-green-400 mb-1">
                  🔐 Almacenamiento Seguro con HashiCorp Vault
                </p>
                <p className="text-green-600 dark:text-green-500">
                  Tus credenciales se almacenan de forma segura en <strong>HashiCorp Vault</strong> con encriptación en reposo. 
                  Solo tú puedes acceder a ellas con tu token de autenticación. 
                  {isLoading && <span className="ml-2 italic">⏳ Cargando...</span>}
                  {error && <span className="ml-2 text-red-500">❌ {error}</span>}
                </p>
              </div>
            </div>
          </CardContent>
        </Card>

        {/* MCP Credentials */}
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <div>
                <div className="flex items-center gap-2">
                  <Key className="h-5 w-5" />
                  <CardTitle>Credenciales MCP</CardTitle>
                </div>
                <CardDescription>
                  Almacena tokens para servicios externos (Jira, Confluence, etc.)
                </CardDescription>
              </div>
              <Button
                onClick={() => setShowMCPForm(!showMCPForm)}
                variant="outline"
                size="sm"
                className="gap-2"
                disabled={availableMCPTypes.length === 0}
              >
                <Plus className="h-4 w-4" />
                Agregar
              </Button>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            {/* Add MCP Form */}
            {showMCPForm && (
              <Card className="border-dashed bg-muted/50">
                <CardContent className="pt-6 space-y-4">
                  {availableMCPTypes.length === 0 && (
                    <div className="flex items-start gap-2 p-3 bg-blue-50 dark:bg-blue-950/20 border border-blue-200 dark:border-blue-800 rounded-md">
                      <AlertCircle className="h-4 w-4 text-blue-600 dark:text-blue-400 shrink-0 mt-0.5" />
                      <p className="text-sm text-blue-900 dark:text-blue-100">
                        <strong>Información:</strong> Ya has configurado todos los tipos de MCP disponibles (GitHub, Jira, Confluence). 
                        Solo se permite un MCP de cada tipo por cuenta. Elimina uno existente si deseas crear uno nuevo del mismo tipo.
                      </p>
                    </div>
                  )}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="space-y-2">
                      <Label htmlFor="mcp-name">
                        Nombre *
                      </Label>
                      <Input
                        id="mcp-name"
                        value={mcpName}
                        onChange={(e) => setMcpName(e.target.value)}
                        placeholder="Ej: Jira Production"
                      />
                    </div>

                    <div className="space-y-2">
                      <Label htmlFor="mcp-type">
                        Tipo de MCP *
                      </Label>
                      {availableMCPTypes.length > 0 ? (
                        <select
                          id="mcp-type"
                          value={mcpType}
                          onChange={(e) => setMcpType(e.target.value as MCPCredential['type'])}
                          className="w-full h-12 px-3 rounded-md border border-input bg-background text-foreground focus:outline-none focus:ring-2 focus:ring-primary"
                        >
                          {availableMCPTypes.map((type) => (
                            <option key={type.value} value={type.value}>
                              {type.label}
                            </option>
                          ))}
                        </select>
                      ) : (
                        <div className="w-full h-12 px-3 rounded-md border border-input bg-muted/50 flex items-center text-muted-foreground">
                          <span className="text-sm">Todos los tipos de MCP ya están configurados</span>
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Campos específicos según el tipo de MCP */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {mcpType === 'github' && (
                      <>
                        <div className="space-y-2">
                          <Label htmlFor="mcp-token">
                            Personal Access Token *
                          </Label>
                          <Input
                            id="mcp-token"
                            type="password"
                            value={mcpToken}
                            onChange={(e) => setMcpToken(e.target.value)}
                            placeholder="ghp_••••••••••••••"
                          />
                          <p className="text-xs text-muted-foreground">
                            <a 
                              href="https://github.com/settings/tokens/new" 
                              target="_blank" 
                              rel="noopener noreferrer"
                              className="text-primary hover:underline inline-flex items-center gap-1"
                            >
                              Crear token
                              <ExternalLink className="h-3 w-3" />
                            </a>
                            {" "}con permisos: <code>repo</code>
                          </p>
                        </div>
                        <div className="space-y-2">
                          <Label htmlFor="mcp-username">
                            Username *
                          </Label>
                          <Input
                            id="mcp-username"
                            value={mcpUsername}
                            onChange={(e) => setMcpUsername(e.target.value)}
                            placeholder="tu-usuario-github"
                          />
                        </div>
                        <div className="space-y-2">
                          <Label htmlFor="mcp-org">
                            Organización (opcional)
                          </Label>
                          <Input
                            id="mcp-org"
                            value={mcpOrg}
                            onChange={(e) => setMcpOrg(e.target.value)}
                            placeholder="tu-organizacion"
                          />
                        </div>
                        <div className="space-y-2">
                          <Label htmlFor="mcp-repo-visibility">
                            Visibilidad de Repos
                          </Label>
                          <select
                            id="mcp-repo-visibility"
                            value={mcpRepoVisibility}
                            onChange={(e) => setMcpRepoVisibility(e.target.value as 'public' | 'private')}
                            className="w-full h-12 px-3 rounded-md border border-input bg-background text-foreground focus:outline-none focus:ring-2 focus:ring-primary"
                          >
                            <option value="private">Private</option>
                            <option value="public">Public</option>
                          </select>
                        </div>
                        <div className="md:col-span-2 flex items-center gap-2">
                          <input
                            type="checkbox"
                            id="mcp-auto-create-repo"
                            checked={mcpAutoCreateRepo}
                            onChange={(e) => setMcpAutoCreateRepo(e.target.checked)}
                            className="h-4 w-4"
                          />
                          <Label htmlFor="mcp-auto-create-repo" className="cursor-pointer">
                            Crear repositorio automáticamente al crear proyecto
                          </Label>
                        </div>
                      </>
                    )}

                    {mcpType === 'jira' && (
                      <>
                        <div className="space-y-2">
                          <Label htmlFor="mcp-url">
                            Jira URL *
                          </Label>
                          <Input
                            id="mcp-url"
                            value={mcpUrl}
                            onChange={(e) => setMcpUrl(e.target.value)}
                            placeholder="https://tu-empresa.atlassian.net"
                          />
                        </div>
                        <div className="space-y-2">
                          <Label htmlFor="mcp-username">
                            Email / Username *
                          </Label>
                          <Input
                            id="mcp-username"
                            value={mcpUsername}
                            onChange={(e) => setMcpUsername(e.target.value)}
                            placeholder="tu-email@ejemplo.com"
                          />
                        </div>
                        <div className="space-y-2">
                          <Label htmlFor="mcp-api-token">
                            API Token *
                          </Label>
                          <Input
                            id="mcp-api-token"
                            type="password"
                            value={mcpApiToken}
                            onChange={(e) => setMcpApiToken(e.target.value)}
                            placeholder="ATATT•••••••••••••"
                          />
                          <p className="text-xs text-muted-foreground">
                            ℹ️ El <strong>Project Key</strong> se genera automáticamente según el nombre del proyecto
                          </p>
                        </div>
                      </>
                    )}

                    {mcpType === 'confluence' && (
                      <>
                        <div className="space-y-2">
                          <Label htmlFor="mcp-url">
                            Confluence URL *
                          </Label>
                          <Input
                            id="mcp-url"
                            value={mcpUrl}
                            onChange={(e) => setMcpUrl(e.target.value)}
                            placeholder="https://tu-empresa.atlassian.net/wiki"
                          />
                          <p className="text-xs text-muted-foreground">
                            ⚠️ La URL debe terminar en <strong>/wiki</strong>
                          </p>
                        </div>
                        <div className="space-y-2">
                          <Label htmlFor="mcp-username">
                            Email / Username *
                          </Label>
                          <Input
                            id="mcp-username"
                            value={mcpUsername}
                            onChange={(e) => setMcpUsername(e.target.value)}
                            placeholder="tu-email@ejemplo.com"
                          />
                          <p className="text-xs text-muted-foreground">
                            ℹ️ Usa el mismo email y token que configuraste para Jira
                          </p>
                        </div>
                        <div className="space-y-2">
                          <Label htmlFor="mcp-api-token">
                            API Token *
                          </Label>
                          <Input
                            id="mcp-api-token"
                            type="password"
                            value={mcpApiToken}
                            onChange={(e) => setMcpApiToken(e.target.value)}
                            placeholder="ATATT•••••••••••••"
                          />
                          <p className="text-xs text-muted-foreground">
                            ℹ️ El <strong>Space Key</strong> se genera automáticamente cuando se crea el proyecto
                          </p>
                        </div>
                      </>
                    )}
                  </div>

                  <div className="flex gap-3">
                    <Button 
                      onClick={handleSaveMCP} 
                      size="sm" 
                      className="gap-2"
                      disabled={availableMCPTypes.length === 0}
                    >
                      <Check className="h-4 w-4" />
                      Guardar
                    </Button>
                    <Button 
                      onClick={() => setShowMCPForm(false)}
                      variant="ghost"
                      size="sm"
                      className="gap-2"
                    >
                      <X className="h-4 w-4" />
                      Cancelar
                    </Button>
                  </div>
                </CardContent>
              </Card>
            )}

            {/* List of MCP Credentials - Grid Responsive */}
            {mcpCredentials.filter(c => c.is_active !== false).length > 0 ? (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {mcpCredentials.filter(c => c.is_active !== false).map((cred) => (
                  <Card key={cred.id} className="border-l-4 border-l-primary hover:shadow-lg transition-shadow">
                    <CardContent className="py-4">
                      <div className="space-y-3">
                        <div className="flex items-start justify-between">
                          <div className="flex-1 min-w-0">
                            <h4 className="font-medium text-foreground truncate">{cred.name}</h4>
                            <span className="inline-block px-2 py-0.5 text-xs rounded-full bg-muted text-muted-foreground mt-1">
                              {cred.type}
                            </span>
                          </div>
                          <Button
                            onClick={() => {
                              if (confirm(`¿Eliminar "${cred.name}"?`)) {
                                deleteMCPCredential(cred.id);
                              }
                            }}
                            variant="ghost"
                            size="icon"
                            className="text-destructive hover:text-destructive shrink-0 -mt-1"
                          >
                            <Trash2 className="h-4 w-4" />
                          </Button>
                        </div>
                        {cred.credentials && cred.credentials.url && (
                          <p className="text-sm text-muted-foreground truncate" title={cred.credentials.url}>
                            {cred.credentials.url}
                          </p>
                        )}
                        {cred.credentials && cred.credentials.username && (
                          <p className="text-sm text-muted-foreground truncate">
                            👤 {cred.credentials.username}
                          </p>
                        )}
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>
            ) : (
              <div className="text-center py-8 text-muted-foreground">
                <Key className="h-12 w-12 mx-auto mb-3 opacity-50" />
                <p>No hay credenciales MCP configuradas</p>
                <p className="text-sm">Haz clic en "Agregar" para empezar</p>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

