/**
 * File processing utilities
 */

export interface ProcessedFile {
  id: string;
  file: File;
  name: string;
  size: number;
  type: string;
  content?: string;
  url?: string;
}

export async function processFile(file: File): Promise<ProcessedFile> {
  return {
    id: crypto.randomUUID(),
    file: file,
    name: file.name,
    size: file.size,
    type: file.type,
  };
}

export async function processFiles(files: File[]): Promise<ProcessedFile[]> {
  return Promise.all(files.map(processFile));
}

export function validateFile(file: File, maxSize?: number): boolean {
  if (maxSize && file.size > maxSize) {
    return false;
  }
  return true;
}

export interface ProcessUploadedFilesOptions {
  maxSize?: number;
  includeBase64?: boolean;
}

export async function processUploadedFiles(
  files: File[],
  options?: ProcessUploadedFilesOptions
): Promise<ProcessedFile[]> {
  // Process and validate uploaded files
  const processedFiles: ProcessedFile[] = [];
  const { maxSize, includeBase64 } = options || {};
  
  for (const file of files) {
    if (validateFile(file, maxSize)) {
      const processed = await processFile(file);
      
      // Optionally include base64 content
      if (includeBase64) {
        try {
          const base64 = await fileToBase64(file);
          processed.content = base64;
        } catch (error) {
          console.error('Failed to convert file to base64:', error);
        }
      }
      
      processedFiles.push(processed);
    }
  }
  
  return processedFiles;
}

/**
 * Convert file to base64
 */
async function fileToBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.readAsDataURL(file);
    reader.onload = () => resolve(reader.result as string);
    reader.onerror = error => reject(error);
  });
}

