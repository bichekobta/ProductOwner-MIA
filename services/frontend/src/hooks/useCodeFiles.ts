import { useMemo } from 'react';
import { mockCodeFiles, mockFileStructure } from '@/lib/mock-data';

export function useCodeFiles() {
  return useMemo(() => mockCodeFiles, []);
}

export function useFileStructure() {
  return useMemo(() => mockFileStructure, []);
}

export function getCodeFile(filePath: string): { language: string; code: string } | null {
  return mockCodeFiles[filePath] || null;
}
