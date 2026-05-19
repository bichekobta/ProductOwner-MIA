'use client';

import { FileText, Upload, Trash2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Separator } from '@/components/ui/separator';
import { ProjectFile, formatFileSize, formatDate } from './types';

interface BrainFilesTabProps {
  files: ProjectFile[];
  onFileUpload: (event: React.ChangeEvent<HTMLInputElement>) => void;
  onRemoveFile: (fileId: string) => void;
}

export default function BrainFilesTab({
  files,
  onFileUpload,
  onRemoveFile
}: BrainFilesTabProps) {
  return (
    <>
      <div className="px-6 py-4">
        <p className="text-sm text-muted-foreground mb-4">
          Sube documentos que los agentes puedan consultar
        </p>
        <label htmlFor="file-upload">
          <Button variant="outline" className="w-full" asChild>
            <span>
              <Upload className="w-4 h-4 mr-2" />
              Subir Archivos
            </span>
          </Button>
        </label>
        <input
          id="file-upload"
          type="file"
          multiple
          className="hidden"
          onChange={onFileUpload}
          accept=".pdf,.doc,.docx,.txt,.md,.json,.xml,.png,.jpg,.jpeg,.gif,.webp,.bmp,.tiff,.tif"
        />
      </div>

      <Separator />

      <ScrollArea className="flex-1 px-6">
        <div className="space-y-2 py-4">
          {files.length === 0 ? (
            <div className="text-center py-12 text-muted-foreground">
              <FileText className="w-12 h-12 mx-auto mb-3 opacity-30" />
              <p className="text-sm">No hay archivos subidos</p>
            </div>
          ) : (
            files.map(file => (
              <div
                key={file.id}
                className="flex items-center gap-3 p-3 rounded-lg border bg-card hover:bg-accent transition-colors"
              >
                <FileText className="w-5 h-5 text-muted-foreground shrink-0" />
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-medium truncate">{file.name}</p>
                  <p className="text-xs text-muted-foreground">
                    {formatFileSize(file.size)} • {formatDate(file.uploadedAt)}
                  </p>
                </div>
                <Button
                  variant="ghost"
                  size="icon"
                  onClick={() => onRemoveFile(file.id)}
                  className="shrink-0"
                >
                  <Trash2 className="w-4 h-4 text-destructive" />
                </Button>
              </div>
            ))
          )}
        </div>
      </ScrollArea>
    </>
  );
}
