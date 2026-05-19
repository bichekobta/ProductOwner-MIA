'use client';

import { useEffect, useMemo, useState } from 'react';
import {
  Folder,
  FolderOpen,
  FileCode,
  FileText,
  ChevronRight,
  ChevronDown,
} from 'lucide-react';
import type { WorkspaceTreeNode } from '@/types/agent-types';

interface FileExplorerProps {
  tree: WorkspaceTreeNode | null;
  onFileSelect: (fileName: string) => void;
  selectedFile: string | null;
  bucket?: string | null;
  prefix?: string | null;
  totalFiles?: number;
}

export default function FileExplorer({
  tree,
  onFileSelect,
  selectedFile,
  bucket,
  prefix,
  totalFiles,
}: FileExplorerProps) {
  const [expandedFolders, setExpandedFolders] = useState<Set<string>>(new Set());

  useEffect(() => {
    if (tree) {
      setExpandedFolders(new Set([tree.path]));
    } else {
      setExpandedFolders(new Set());
    }
  }, [tree]);

  const nodesToRender = useMemo(() => {
    if (!tree) {
      return [];
    }
    if (tree.path === '.' && tree.children) {
      return tree.children;
    }
    return [tree];
  }, [tree]);

  const toggleFolder = (path: string) => {
    const newExpanded = new Set(expandedFolders);
    if (newExpanded.has(path)) {
      newExpanded.delete(path);
    } else {
      newExpanded.add(path);
    }
    setExpandedFolders(newExpanded);
  };

  const renderNode = (node: WorkspaceTreeNode, depth: number = 0) => {
    const currentPath = node.path || node.name;
    const isExpanded = expandedFolders.has(currentPath);
    const isSelected = selectedFile === currentPath;

    if (node.type === 'folder') {
      return (
        <div key={currentPath}>
          <button
            onClick={() => toggleFolder(currentPath)}
            className="w-full flex items-center gap-2 px-2 py-1 hover:bg-muted rounded text-sm text-muted-foreground transition-colors"
            style={{ paddingLeft: `${depth * 16 + 8}px` }}
          >
            {isExpanded ? (
              <ChevronDown className="w-4 h-4 flex-shrink-0" />
            ) : (
              <ChevronRight className="w-4 h-4 flex-shrink-0" />
            )}
            {isExpanded ? (
              <FolderOpen className="w-4 h-4 text-primary flex-shrink-0" />
            ) : (
              <Folder className="w-4 h-4 text-primary flex-shrink-0" />
            )}
            <span>{node.name}</span>
          </button>
          {isExpanded &&
            node.children?.map((child) => renderNode(child, depth + 1))}
        </div>
      );
    }

    return (
      <button
        key={currentPath}
        onClick={() => onFileSelect(currentPath)}
        className={`
          w-full flex items-center gap-2 px-2 py-1 rounded text-sm transition-colors
          ${
            isSelected
              ? 'bg-primary text-primary-foreground'
              : 'text-muted-foreground hover:bg-muted'
          }
        `}
        style={{ paddingLeft: `${depth * 16 + 32}px` }}
      >
        {node.name.endsWith('.tsx') || node.name.endsWith('.ts') || node.name.endsWith('.py') ? (
          <FileCode className="w-4 h-4 text-green-400 flex-shrink-0" />
        ) : (
          <FileText className="w-4 h-4 text-muted-foreground flex-shrink-0" />
        )}
        <span className="truncate">{node.name}</span>
      </button>
    );
  };

  return (
    <div className="h-full overflow-auto p-4">
      <div className="mb-3">
        <h4 className="text-xs font-semibold text-muted-foreground uppercase">
          Explorador
        </h4>
        <p className="text-[11px] text-muted-foreground mt-1">
          {bucket ? (
            <span className="font-mono">
              s3://{bucket}{prefix ? `/${prefix}` : ''}
            </span>
          ) : (
            'Bucket no disponible'
          )}
        </p>
        {typeof totalFiles === 'number' && (
          <p className="text-[11px] text-muted-foreground">
            {totalFiles} archivos listados
          </p>
        )}
      </div>
      <div className="space-y-0.5">
        {nodesToRender.length > 0 ? (
          nodesToRender.map((node) => renderNode(node))
        ) : (
          <div className="text-xs text-muted-foreground">
            No hay archivos disponibles en el workspace.
          </div>
        )}
      </div>
    </div>
  );
}
