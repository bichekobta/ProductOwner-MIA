"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useProjectStore } from "@/store/project-store";
import { useCredentialsStore } from "@/store/credentials-store";
import { ensureProjectSession } from "@/lib/session-api";
import { MissingCredentialsDialog } from "./missing-credentials-dialog";
import { Plus, X, Paperclip, FileText, AlertCircle, File, FileType } from "lucide-react";
import { Tooltip, TooltipTrigger, TooltipContent } from "@/components/ui/tooltip";

interface CreateProjectDialogProps {
  isOpen: boolean;
  onClose: () => void;
}

interface AttachedFile {
  id: string;
  file: File;
  name: string;
  size: number;
  type: string;
}

export function CreateProjectDialog({ isOpen, onClose }: CreateProjectDialogProps) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [jiraKey, setJiraKey] = useState("");  // Optional Jira key override
  const [attachedFiles, setAttachedFiles] = useState<AttachedFile[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [showMissingCredentials, setShowMissingCredentials] = useState(false);
  const [missingCredentials, setMissingCredentials] = useState<string[]>([]);
  const [showAdvanced, setShowAdvanced] = useState(false);  // Toggle for advanced options
  const router = useRouter();
  const { addProject } = useProjectStore();
  const { mcpCredentials, fetchCredentials, getMCPCredential } = useCredentialsStore();

  // Cargar credenciales cuando se abre el diálogo
  useEffect(() => {
    if (isOpen) {
      fetchCredentials();
    }
  }, [isOpen, fetchCredentials]);

  // Validar credenciales MCP requeridas (GitHub, Jira y Confluence)
  const validateRequiredCredentials = (): { isValid: boolean; missing: string[] } => {
    const required: Array<'github' | 'jira' | 'confluence'> = ['github', 'jira', 'confluence'];
    const missing: string[] = [];

    required.forEach((type) => {
      const credential = getMCPCredential(type);
      if (!credential || !credential.is_active) {
        missing.push(type);
      }
    });

    return {
      isValid: missing.length === 0,
      missing,
    };
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    
    if (!name.trim()) return;

    // 🔒 Validar credenciales MCP requeridas antes de crear el proyecto
    const validation = validateRequiredCredentials();
    if (!validation.isValid) {
      setMissingCredentials(validation.missing);
      setShowMissingCredentials(true);
      return;
    }

    setIsLoading(true);
    
    try {
      // 🔒 Validación frontend: Verificar si ya existe un proyecto con ese nombre
      const { projects } = useProjectStore.getState();
      const duplicateProject = projects.find(
        (p) => p.name.toLowerCase().trim() === name.toLowerCase().trim()
      );
      
      if (duplicateProject) {
        alert(`❌ Ya existe un proyecto con el nombre "${duplicateProject.name}". Por favor, elige otro nombre.`);
        setIsLoading(false);
        return;
      }
      
      // Now addProject is async and returns the created project
      // Extract File objects from attachedFiles
      const files = attachedFiles.length > 0
        ? attachedFiles.map(af => af.file)
        : undefined;

      const newProject = await addProject({
        name: name.trim(),
        description: description.trim() || undefined,
        code: jiraKey.trim() || undefined,  // Optional Jira key override

        status: 'active',
      }, files);

      // Create orchestrator session and get the session_id
      const sessionId = await ensureProjectSession({
        projectId: newProject.id,
        projectName: newProject.name,
        description: newProject.description,
      });

      console.log('✅ Project and session created:', {
        projectId: newProject.id,
        sessionId
      });

      // Limpiar formulario
      setName("");
      setDescription("");
      setAttachedFiles([]);

      // Cerrar modal
      onClose();
      
      // 🔥 FIX: Navigate using projectId, not sessionId
      router.push(`/dashboard/reqagent?project=${encodeURIComponent(newProject.id)}`);
    } catch (error) {
      console.error("❌ Error creating project:", error);
      alert(`Error al crear el proyecto: ${error instanceof Error ? error.message : 'Unknown error'}`);
    } finally {
      setIsLoading(false);
    }
  };

  // Formatear tamaño de archivo
  const formatFileSize = (bytes: number): string => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  // Obtener icono y color según el tipo de archivo
  const getFileIcon = (fileName: string, fileType: string) => {
    const extension = fileName.split('.').pop()?.toLowerCase() || '';
    const iconClass = "h-5 w-5";

    if (extension === 'pdf' || fileType.includes('pdf')) {
      return {
        icon: <FileText className={iconClass} />,
        color: "text-red-500",
        bgColor: "bg-red-50 dark:bg-red-950/20",
        borderColor: "border-red-200 dark:border-red-800",
        label: "PDF"
      };
    } else if (['doc', 'docx'].includes(extension) || fileType.includes('word') || fileType.includes('document')) {
      return {
        icon: <FileType className={iconClass} />,
        color: "text-blue-500",
        bgColor: "bg-blue-50 dark:bg-blue-950/20",
        borderColor: "border-blue-200 dark:border-blue-800",
        label: "Word"
      };
    } else if (['txt', 'md'].includes(extension) || fileType.includes('text') || fileType.includes('markdown')) {
      return {
        icon: <FileText className={iconClass} />,
        color: "text-gray-500",
        bgColor: "bg-gray-50 dark:bg-gray-950/20",
        borderColor: "border-gray-200 dark:border-gray-800",
        label: extension.toUpperCase()
      };
    } else if (['png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'tiff', 'tif'].includes(extension) || fileType.startsWith('image/')) {
      return {
        icon: <FileText className={iconClass} />,
        color: "text-green-500",
        bgColor: "bg-green-50 dark:bg-green-950/20",
        borderColor: "border-green-200 dark:border-green-800",
        label: "IMG"
      };
    } else {
      return {
        icon: <File className={iconClass} />,
        color: "text-muted-foreground",
        bgColor: "bg-muted/20",
        borderColor: "border-border",
        label: extension.toUpperCase() || "FILE"
      };
    }
  };

  // Manejar adjuntar archivos
  const handleAttachFiles = () => {
    // Validar máximo de archivos
    if (attachedFiles.length >= 3) {
      alert('❌ Ya has alcanzado el máximo de 3 archivos adjuntos. Elimina uno antes de agregar otro.');
      return;
    }

    const input = document.createElement('input');
    input.type = 'file';
    input.multiple = true;
    input.accept = '.pdf,.doc,.docx,.txt,.md,.png,.jpg,.jpeg,.gif,.webp,.bmp,.tiff,.tif';
    input.onchange = (e) => {
      const files = Array.from((e.target as HTMLInputElement).files || []);

      // Validar formato de archivos
      const MAX_SIZE = 100 * 1024 * 1024; // 100MB
      const allowedTypes = ['.pdf', '.doc', '.docx', '.txt', '.md', '.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.tiff', '.tif'];
      const allowedMimeTypes = [
        'application/pdf',
        'application/msword',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        'text/plain',
        'text/markdown',
        'image/png',
        'image/jpeg',
        'image/jpg',
        'image/gif',
        'image/webp',
        'image/bmp',
        'image/tiff'
      ];
      
      const validFiles: File[] = [];
      const errors: string[] = [];
      
      files.forEach((file) => {
        // Validar formato
        const fileExtension = '.' + file.name.split('.').pop()?.toLowerCase();
        const isValidType = allowedTypes.includes(fileExtension) || 
                           allowedMimeTypes.includes(file.type);
        
        if (!isValidType) {
          errors.push(`"${file.name}" no es un formato válido. Solo se permiten PDF, DOC, DOCX, TXT, MD e imágenes (PNG, JPG, GIF, WEBP, BMP, TIFF).`);
          return;
        }
        
        // Validar tamaño
        if (file.size > MAX_SIZE) {
          errors.push(`"${file.name}" excede el tamaño máximo de 100MB.`);
          return;
        }
        
        validFiles.push(file);
      });
      
      // Validar cantidad total de archivos
      const totalFiles = attachedFiles.length + validFiles.length;
      if (totalFiles > 3) {
        const remaining = 3 - attachedFiles.length;
        alert(`❌ Solo puedes adjuntar ${remaining} archivo(s) más. El máximo es 3 archivos.`);
        return;
      }
      
      // Mostrar errores si los hay
      if (errors.length > 0) {
        alert('❌ Errores al adjuntar archivos:\n\n' + errors.join('\n'));
        return;
      }
      
      // Agregar archivos válidos
      if (validFiles.length > 0) {
        const newFiles: AttachedFile[] = validFiles.map(file => ({
          id: crypto.randomUUID(),
          file,
          name: file.name,
          size: file.size,
          type: file.type
        }));
        setAttachedFiles(prev => [...prev, ...newFiles]);
      }
    };
    input.click();
  };

  // Eliminar archivo adjunto
  const handleRemoveFile = (fileId: string) => {
    setAttachedFiles(prev => prev.filter(f => f.id !== fileId));
  };

  const handleClose = () => {
    setName("");
    setDescription("");
    setJiraKey("");
    setAttachedFiles([]);
    setShowAdvanced(false);
    onClose();
  };

  if (!isOpen) return null;

  return (
    <>
      <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
        <div className="bg-background border border-border rounded-lg shadow-lg w-full max-w-2xl max-h-[90vh] overflow-y-auto">
        <div className="flex items-center justify-between p-6 border-b border-border">
          <h2 className="text-lg font-semibold text-foreground">
            Crear Nuevo Proyecto
          </h2>
          <Button
            variant="ghost"
            size="icon"
            onClick={handleClose}
            className="h-8 w-8"
          >
            <X className="h-4 w-4" />
          </Button>
        </div>
        
        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          <div className="space-y-2">
            <label htmlFor="project-name" className="text-sm font-medium text-foreground">
              Nombre del Proyecto *
            </label>
            <Input
              id="project-name"
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Ej: Sistema de Gestión de Inventarios"
              required
              disabled={isLoading}
              className="w-full"
            />
          </div>
          
          <div className="space-y-2">
            <label htmlFor="project-description" className="text-sm font-medium text-foreground">
              Descripción (opcional)
            </label>
            <Textarea
              id="project-description"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Describe brevemente el propósito del proyecto..."
              disabled={isLoading}
              rows={3}
              className="w-full resize-none"
            />
          </div>

          {/* Área de Contexto RAG - Adjuntar Documentos */}
          <div className="space-y-2">
            <label className="text-sm font-medium text-foreground">
              Contexto del Proyecto (RAG)
            </label>
            <div className="border border-border rounded-lg p-4 bg-muted/20 space-y-3">
              <div className="flex items-start gap-3">
                <div className="p-2 rounded-lg bg-primary/10 shrink-0">
                  <Paperclip className="h-4 w-4 text-primary" />
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-medium text-foreground mb-1">
                    Adjunta documentos de contexto
                  </p>
                  <p className="text-xs text-muted-foreground mb-3">
                    Agrega documentos (PDF, DOC, DOCX, TXT, MD) o imágenes (PNG, JPG, GIF, WEBP, BMP, TIFF) para que el agente tenga contexto desde el inicio.
                    Máximo 3 archivos, 100MB cada uno.
                  </p>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={handleAttachFiles}
                    disabled={isLoading || attachedFiles.length >= 3}
                    className="w-full sm:w-auto"
                  >
                    <Paperclip className="h-4 w-4 mr-2" />
                    Adjuntar Documentos
                  </Button>
                </div>
              </div>

              {/* Lista de archivos adjuntos - Horizontal */}
              {attachedFiles.length > 0 && (
                <div className="pt-2 border-t border-border">
                  <div className="flex gap-3 overflow-x-auto pb-2 -mx-1 px-1 scrollbar-thin scrollbar-thumb-muted-foreground/20 scrollbar-track-transparent hover:scrollbar-thumb-muted-foreground/40">
                    {attachedFiles.map((file) => {
                      const fileInfo = getFileIcon(file.name, file.type);
                      return (
                        <Tooltip key={file.id}>
                          <TooltipTrigger asChild>
                            <div
                              className={`flex flex-col items-center gap-2 p-3 rounded-lg border ${fileInfo.borderColor} ${fileInfo.bgColor} min-w-[110px] max-w-[130px] shrink-0 relative group cursor-pointer transition-all hover:shadow-md hover:scale-105`}
                            >
                              <div className={`${fileInfo.color} flex items-center justify-center`}>
                                {fileInfo.icon}
                              </div>
                              <div className="w-full text-center min-h-[50px] flex flex-col justify-center">
                                <p className="text-xs font-medium text-foreground truncate w-full px-1">
                                  {file.name.length > 18 ? `${file.name.substring(0, 15)}...` : file.name}
                                </p>
                                <p className="text-[10px] text-muted-foreground mt-1">
                                  {formatFileSize(file.size)}
                                </p>
                                <span className="text-[10px] font-semibold text-muted-foreground mt-0.5">
                                  {fileInfo.label}
                                </span>
                              </div>
                              <Button
                                type="button"
                                variant="ghost"
                                size="icon"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  handleRemoveFile(file.id);
                                }}
                                disabled={isLoading}
                                className="absolute top-1 right-1 h-6 w-6 opacity-0 group-hover:opacity-100 transition-opacity hover:bg-destructive/10 hover:text-destructive z-10"
                              >
                                <X className="h-3.5 w-3.5" />
                              </Button>
                            </div>
                          </TooltipTrigger>
                          <TooltipContent side="top" className="max-w-xs z-50">
                            <p className="font-medium break-words">{file.name}</p>
                            <p className="text-xs text-muted-foreground mt-1">
                              {formatFileSize(file.size)} • {fileInfo.label}
                            </p>
                          </TooltipContent>
                        </Tooltip>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* Contador de archivos y mensaje informativo - Debajo del área */}
              <div className="pt-2 border-t border-border space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs text-muted-foreground font-medium">
                    {attachedFiles.length}/3 archivos
                  </span>
                </div>
                {attachedFiles.length === 0 && (
                  <div className="flex items-start gap-2 p-2 bg-blue-50 dark:bg-blue-950/20 border border-blue-200 dark:border-blue-800 rounded-md">
                    <AlertCircle className="h-3.5 w-3.5 text-blue-600 dark:text-blue-400 shrink-0 mt-0.5" />
                    <p className="text-xs text-blue-900 dark:text-blue-100">
                      <strong>Tip:</strong> Adjuntar documentos aquí ayuda al agente a entender mejor el contexto del proyecto 
                      y reduce la necesidad de hacer preguntas adicionales.
                    </p>
                  </div>
                )}
              </div>
            </div>
          </div>
          
          {/* ...existing code... */}
          
          <div className="flex gap-3 pt-4">
            <Button
              type="button"
              variant="outline"
              onClick={handleClose}
              disabled={isLoading}
              className="flex-1"
            >
              Cancelar
            </Button>
            <Button
              type="submit"
              disabled={!name.trim() || isLoading}
              className="flex-1"
            >
              {isLoading ? (
                "Creando..."
              ) : (
                <>
                  <Plus className="h-4 w-4" />
                  Crear Proyecto
                </>
              )}
            </Button>
          </div>
        </form>
      </div>
    </div>

    <MissingCredentialsDialog
      isOpen={showMissingCredentials}
      onClose={() => setShowMissingCredentials(false)}
      missingCredentials={missingCredentials}
    />
    </>
  );
}
