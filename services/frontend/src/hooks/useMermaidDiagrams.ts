import { useMemo } from 'react';

export type DiagramType = 'architecture' | 'database' | 'sequence' | 'component';

export interface ArchitectDiagrams {
  architecture?: string;
  database?: string;
  sequence?: string;
  components?: string;
  metadata?: any;
}

export function useMermaidDiagrams(realDiagrams?: ArchitectDiagrams | null) {
  return useMemo(() => {
    // 🔥 CORRECCIÓN: Solo usar diagramas reales, NO mocks
    // Si hay diagramas reales, usarlos; si no, retornar vacío
    if (realDiagrams) {
      return {
        architecture: realDiagrams.architecture || '',
        database: realDiagrams.database || '',
        sequence: realDiagrams.sequence || '',
        component: realDiagrams.components || '',
      };
    }
    // Retornar vacío en lugar de mocks
    return {
      architecture: '',
      database: '',
      sequence: '',
      component: '',
    };
  }, [realDiagrams]);
}

export function getMermaidDiagram(type: DiagramType, realDiagrams?: ArchitectDiagrams | null): string {
  // 🔥 CORRECCIÓN: Solo usar diagramas reales, NO mocks
  if (realDiagrams) {
    switch (type) {
      case 'architecture':
        return realDiagrams.architecture || '';
      case 'database':
        return realDiagrams.database || '';
      case 'sequence':
        return realDiagrams.sequence || '';
      case 'component':
        return realDiagrams.components || '';
      default:
        return '';
    }
  }
  // Retornar vacío en lugar de mocks
  return '';
}
