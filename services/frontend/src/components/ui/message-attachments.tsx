'use client';

import * as React from 'react';
import { FileText, File, Image, FileCode, FileSpreadsheet, X } from 'lucide-react';
import { AttachedFile } from '@/types/agent-types';
import { cn } from '@/lib/utils';

interface MessageAttachmentsProps {
  files: AttachedFile[];
  isUser?: boolean;
  onRemove?: (fileId: string) => void;
  formatFileSize?: (bytes: number) => string;
}

// Función para verificar si el archivo es una imagen
function isImageFile(type: string): boolean {
  return type.startsWith('image/') || 
         ['image/jpeg', 'image/jpg', 'image/png', 'image/gif', 'image/webp', 'image/svg+xml'].includes(type);
}

// Función para obtener el icono según el tipo de archivo
function getFileIcon(type: string) {
  if (type.includes('pdf')) return FileText;
  if (type.includes('image')) return Image;
  if (type.includes('text') || type.includes('markdown') || type.includes('json') || type.includes('xml')) return FileCode;
  if (type.includes('spreadsheet') || type.includes('csv') || type.includes('excel')) return FileSpreadsheet;
  return File;
}

// Función para formatear tamaño de archivo
function formatFileSize(bytes: number): string {
  if (bytes === 0) return '0 Bytes';
  const k = 1024;
  const sizes = ['Bytes', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

// Componente individual para cada archivo
function AttachmentItem({ 
  file, 
  isUser, 
  onRemove, 
  formatFileSize: sizeFormatter 
}: { 
  file: AttachedFile; 
  isUser: boolean; 
  onRemove?: (fileId: string) => void;
  formatFileSize: (bytes: number) => string;
}) {
  const Icon = getFileIcon(file.type);
  const [fileUrl, setFileUrl] = React.useState<string | null>(null);
  const [imageError, setImageError] = React.useState(false);
  const isImage = isImageFile(file.type);

  React.useEffect(() => {
    if (file.file) {
      const url = URL.createObjectURL(file.file);
      setFileUrl(url);
      return () => {
        URL.revokeObjectURL(url);
      };
    }
  }, [file.file]);

  // Si es una imagen, mostrar vista previa
  if (isImage && fileUrl && !imageError) {
    return (
      <div className="group relative mt-2">
        <div className="relative rounded-lg overflow-hidden border border-border bg-muted/30">
          {/* Vista previa de la imagen */}
          <a
            href={fileUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="block"
            title="Haz clic para ver imagen en tamaño completo"
          >
            <img
              src={fileUrl}
              alt={file.name}
              className="max-w-full h-auto max-h-[300px] object-contain cursor-pointer"
              onError={() => setImageError(true)}
              loading="lazy"
            />
          </a>
          
          {/* Información de la imagen (overlay al hacer hover) */}
          <div className="absolute bottom-0 left-0 right-0 bg-black/60 text-white p-2 opacity-0 group-hover:opacity-100 transition-opacity">
            <p className="text-xs font-medium truncate" title={file.name}>
              {file.name}
            </p>
            <p className="text-xs opacity-80">
              {sizeFormatter(file.size)}
            </p>
          </div>

          {/* Botón para eliminar (solo si es mensaje del usuario) */}
          {isUser && onRemove && file.file && (
            <button
              onClick={(e) => {
                e.stopPropagation();
                onRemove(file.id);
              }}
              className="absolute top-2 right-2 p-1.5 rounded-full bg-black/60 hover:bg-destructive/80 text-white transition-colors opacity-0 group-hover:opacity-100"
              title="Eliminar imagen"
            >
              <X className="w-4 h-4" />
            </button>
          )}
        </div>
      </div>
    );
  }

  // Para archivos no-imagen, mostrar el diseño original
  return (
    <div
      className={cn(
        "group relative flex items-center gap-2 px-3 py-2 rounded-lg border transition-all",
        "hover:shadow-md",
        isUser
          ? "bg-primary/10 border-primary/20 text-primary-foreground"
          : "bg-muted/50 border-border text-foreground"
      )}
    >
      {/* Icono del archivo */}
      <Icon className="w-4 h-4 shrink-0" />

      {/* Información del archivo */}
      <div className="flex-1 min-w-0">
        <p className="text-xs font-medium truncate max-w-[200px]" title={file.name}>
          {file.name}
        </p>
        <p className="text-xs opacity-70">
          {sizeFormatter(file.size)}
        </p>
      </div>

      {/* Botón para abrir/descargar archivo (solo si está disponible) */}
      {fileUrl && (
        <a
          href={fileUrl}
          download={file.name}
          target="_blank"
          rel="noopener noreferrer"
          className="ml-1 p-1 rounded hover:bg-background/20 transition-colors"
          title="Abrir archivo"
        >
          <File className="w-3.5 h-3.5" />
        </a>
      )}

      {/* Botón para eliminar (solo si es mensaje del usuario y hay handler) */}
      {isUser && onRemove && file.file && (
        <button
          onClick={() => onRemove(file.id)}
          className="ml-1 p-1 rounded hover:bg-destructive/20 transition-colors opacity-0 group-hover:opacity-100"
          title="Eliminar archivo"
        >
          <X className="w-3.5 h-3.5" />
        </button>
      )}
    </div>
  );
}

export function MessageAttachments({ 
  files, 
  isUser = false, 
  onRemove,
  formatFileSize: customFormatFileSize 
}: MessageAttachmentsProps) {
  if (!files || files.length === 0) return null;

  const sizeFormatter = customFormatFileSize || formatFileSize;

  return (
    <div className="flex flex-wrap gap-2 mt-2">
      {files.map((file) => (
        <AttachmentItem
          key={file.id}
          file={file}
          isUser={isUser}
          onRemove={onRemove}
          formatFileSize={sizeFormatter}
        />
      ))}
    </div>
  );
}

