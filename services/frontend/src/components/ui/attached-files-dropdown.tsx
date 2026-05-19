"use client";

import { Button } from "@/components/ui/button";
import { X, FileText, File, FileType } from "lucide-react";
import { Tooltip, TooltipTrigger, TooltipContent } from "@/components/ui/tooltip";

interface AttachedFile {
  id: string;
  file: File;
  name: string;
  size: number;
  type: string;
}

interface AttachedFilesDropdownProps {
  files: AttachedFile[];
  onRemoveFile: (fileId: string) => void;
  formatFileSize: (bytes: number) => string;
}

// Obtener icono y color según el tipo de archivo
function getFileIcon(fileName: string, fileType: string) {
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
  } else {
    return {
      icon: <File className={iconClass} />,
      color: "text-muted-foreground",
      bgColor: "bg-muted/20",
      borderColor: "border-border",
      label: extension.toUpperCase() || "FILE"
    };
  }
}

export function AttachedFilesDropdown({
  files,
  onRemoveFile,
  formatFileSize,
}: AttachedFilesDropdownProps) {
  if (files.length === 0) return null;

  return (
    <div className="space-y-2">
      {/* Contador de archivos */}
      <div className="flex items-center justify-between">
        <span className="text-xs text-muted-foreground font-medium">
          {files.length}/3 archivos adjuntos
        </span>
      </div>
      
      {/* Lista de archivos adjuntos - Horizontal */}
      <div className="flex gap-3 overflow-x-auto pb-2 -mx-1 px-1 scrollbar-thin scrollbar-thumb-muted-foreground/20 scrollbar-track-transparent hover:scrollbar-thumb-muted-foreground/40">
        {files.map((file) => {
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
                      onRemoveFile(file.id);
                    }}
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
  );
}
