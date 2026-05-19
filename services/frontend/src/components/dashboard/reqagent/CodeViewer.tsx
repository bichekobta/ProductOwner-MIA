'use client';

import { useEffect, useState } from 'react';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';
import { vscDarkPlus } from 'react-syntax-highlighter/dist/cjs/styles/prism';
import { FileText, Loader2 } from 'lucide-react';
import type { WorkspaceUploadFile } from '@/types/agent-types';
import { downloadFileWithFallback, type FileDownloadResult } from '@/services/fileDownloadService';

interface CodeViewerProps {
  fileName: string | null;
  content?: string | null;
  storageInfo?: WorkspaceUploadFile | null;
  bucket?: string | null;
  projectId?: string | null;
  githubRepo?: string | null; // Format: "owner/repo"
  githubBranch?: string | null;
}

function detectLanguage(path: string | null): string {
  if (!path) {
    return 'text';
  }
  if (path.endsWith('.ts') || path.endsWith('.tsx')) return 'typescript';
  if (path.endsWith('.js') || path.endsWith('.jsx')) return 'javascript';
  if (path.endsWith('.py')) return 'python';
  if (path.endsWith('.md')) return 'markdown';
  if (path.endsWith('.json')) return 'json';
  if (path.endsWith('.yml') || path.endsWith('.yaml')) return 'yaml';
  if (path.endsWith('.java')) return 'java';
  if (path.endsWith('.go')) return 'go';
  if (path.endsWith('.rb')) return 'ruby';
  if (path.endsWith('.swift')) return 'swift';
  return 'text';
}

function formatBytes(bytes?: number): string {
  if (!bytes && bytes !== 0) {
    return '';
  }
  if (bytes === 0) {
    return '0 B';
  }
  const sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(1024));
  const value = bytes / Math.pow(1024, i);
  return `${value.toFixed(1)} ${sizes[i]}`;
}

export default function CodeViewer({
  fileName,
  content,
  storageInfo,
  bucket,
  projectId,
  githubRepo,
  githubBranch,
}: CodeViewerProps) {
  const language = detectLanguage(fileName);
  const [loadingContent, setLoadingContent] = useState(false);
  const [fetchedContent, setFetchedContent] = useState<string | null>(null);
  const [fetchError, setFetchError] = useState<string | null>(null);
  const [downloadSource, setDownloadSource] = useState<'minio' | 'workspace' | 'github' | null>(null);

  // Obtener contenido con fallback automático: MinIO -> Workspace -> GitHub
  useEffect(() => {
    if (!fileName || content || !projectId) {
      return;
    }

    const fetchWithFallback = async () => {
      setLoadingContent(true);
      setFetchError(null);
      setDownloadSource(null);
      
      try {
        // Extract file path from storage info or use fileName
        const filePath = storageInfo?.object_name?.split('/').slice(2).join('/') || fileName;
        
        const result: FileDownloadResult = await downloadFileWithFallback({
          projectId,
          filePath,
          githubRepo: githubRepo || undefined,
          githubBranch: githubBranch || undefined,
        });
        
        setFetchedContent(result.content);
        setDownloadSource(result.source);
      } catch (error) {
        console.error('❌ [CodeViewer] All download sources failed:', error);
        setFetchError(error instanceof Error ? error.message : 'Error al obtener el archivo');
      } finally {
        setLoadingContent(false);
      }
    };

    fetchWithFallback();
  }, [fileName, content, projectId, storageInfo?.object_name, githubRepo, githubBranch]);

  if (!fileName) {
    return (
      <div className="h-full flex items-center justify-center text-muted-foreground">
        <div className="text-center">
          <FileText className="w-16 h-16 mx-auto mb-4 text-muted-foreground" />
          <p>Selecciona un archivo para ver su contenido</p>
        </div>
      </div>
    );
  }

  const storagePath =
    bucket && storageInfo?.object_name
      ? `s3://${bucket}/${storageInfo.object_name}`
      : storageInfo?.object_name;

  // Usar contenido del snapshot, luego el obtenido de MinIO
  const displayContent = content || fetchedContent;

  return (
    <div className="h-full overflow-auto">
      <div className="sticky top-0 border-b border-border bg-background/50 px-4 py-3 z-10">
        <p className="text-sm text-muted-foreground font-mono">{fileName}</p>
        <div className="flex items-center gap-3">
          {storagePath && (
            <p className="text-[11px] text-muted-foreground">
              {storagePath}
              {storageInfo?.size ? ` • ${formatBytes(storageInfo.size)}` : ''}
            </p>
          )}
          {downloadSource && (
            <span className="inline-flex items-center px-2 py-0.5 rounded text-[10px] font-medium bg-primary/10 text-primary">
              {downloadSource === 'minio' && '☁️ MinIO'}
              {downloadSource === 'workspace' && '📁 Workspace'}
              {downloadSource === 'github' && '🐙 GitHub'}
            </span>
          )}
        </div>
      </div>

      {loadingContent ? (
        <div className="p-6 flex items-center justify-center">
          <div className="flex flex-col items-center gap-3 text-muted-foreground">
            <Loader2 className="w-6 h-6 animate-spin" />
            <p className="text-sm">Descargando archivo...</p>
            <p className="text-xs opacity-70">Probando: MinIO → Workspace → GitHub</p>
          </div>
        </div>
      ) : displayContent ? (
        <SyntaxHighlighter
          language={language}
          style={vscDarkPlus}
          customStyle={{
            margin: 0,
            padding: '1.5rem',
            background: 'transparent',
            fontSize: '0.875rem',
          }}
          showLineNumbers
          wrapLines
        >
          {displayContent}
        </SyntaxHighlighter>
      ) : (
        <div className="p-6 text-sm text-muted-foreground space-y-3">
          {fetchError ? (
            <>
              <p className="text-destructive">Error al obtener el archivo: {fetchError}</p>
              {storagePath && (
                <p>
                  Intenta descargarlo desde <span className="font-mono">{storagePath}</span>
                </p>
              )}
            </>
          ) : (
            <>
              <p>La vista previa no está disponible para este archivo.</p>
              {storagePath && (
                <p>
                  Descárgalo desde <span className="font-mono">{storagePath}</span> para revisarlo localmente.
                </p>
              )}
              {!storagePath && (
                <p>El archivo fue subido al almacenamiento del Developer Agent.</p>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}
