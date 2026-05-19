/**
 * File Download Service with Multi-Level Fallback
 * 
 * Implements a 3-tier fallback strategy for downloading project files:
 * 1. MinIO (fastest, local cache)
 * 2. Workspace (direct from developer-agent, if not cleaned up yet)
 * 3. GitHub (always available, public repository)
 * 
 * This ensures files are always accessible even when MinIO upload fails
 * or workspace cleanup happens before MinIO sync completes.
 */

export interface FileDownloadResult {
  content: string;
  source: 'minio' | 'workspace' | 'github';
  metadata?: {
    size_bytes?: number;
    encoding?: string;
    [key: string]: any;
  };
}

export interface FileDownloadOptions {
  projectId: string;
  filePath: string;
  githubRepo?: string; // Format: "owner/repo"
  githubBranch?: string; // Default: "main"
}

/**
 * Download file with automatic fallback across multiple sources.
 * 
 * @param options - Download options including project ID and file path
 * @returns Promise with file content and metadata
 * @throws Error if all sources fail
 */
export async function downloadFileWithFallback(
  options: FileDownloadOptions
): Promise<FileDownloadResult> {
  const { projectId, filePath, githubRepo, githubBranch = 'main' } = options;
  
  const errors: Array<{ source: string; error: string }> = [];
  
  // Level 1: Try MinIO (fastest)
  try {
    const result = await downloadFromMinIO(projectId, filePath);
    console.log(`✅ [FileDownload] Success from MinIO: ${filePath}`);
    return result;
  } catch (error) {
    const errorMsg = error instanceof Error ? error.message : 'Unknown error';
    errors.push({ source: 'MinIO', error: errorMsg });
    console.warn(`⚠️  [FileDownload] MinIO failed for ${filePath}: ${errorMsg}`);
  }
  
  // Level 2: Try Workspace (fallback if workspace not cleaned yet)
  try {
    const result = await downloadFromWorkspace(projectId, filePath);
    console.log(`✅ [FileDownload] Success from Workspace: ${filePath}`);
    return result;
  } catch (error) {
    const errorMsg = error instanceof Error ? error.message : 'Unknown error';
    errors.push({ source: 'Workspace', error: errorMsg });
    console.warn(`⚠️  [FileDownload] Workspace failed for ${filePath}: ${errorMsg}`);
  }
  
  // Level 3: Try GitHub (last resort, always available)
  if (githubRepo) {
    try {
      const result = await downloadFromGitHub(githubRepo, filePath, githubBranch);
      console.log(`✅ [FileDownload] Success from GitHub: ${filePath}`);
      return result;
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : 'Unknown error';
      errors.push({ source: 'GitHub', error: errorMsg });
      console.error(`❌ [FileDownload] GitHub failed for ${filePath}: ${errorMsg}`);
    }
  } else {
    errors.push({ source: 'GitHub', error: 'No repository configured' });
  }
  
  // All sources failed
  const errorDetails = errors.map(e => `${e.source}: ${e.error}`).join(' | ');
  throw new Error(
    `Failed to download ${filePath} from all sources. Errors: ${errorDetails}`
  );
}

/**
 * Download file from MinIO via storage-service.
 */
async function downloadFromMinIO(
  projectId: string,
  filePath: string
): Promise<FileDownloadResult> {
  const storageServiceUrl = process.env.NEXT_PUBLIC_STORAGE_SERVICE_URL || 'http://localhost:8206';
  
  // Construct MinIO object path: {project_id}/Developer/{file_path}
  const objectName = `${projectId}/Developer/${filePath}`;
  
  const response = await fetch(
    `${storageServiceUrl}/v1/files/${encodeURIComponent(objectName)}?project_id=${projectId}`,
    {
      headers: {
        'Accept': 'text/plain, application/json, */*',
      },
    }
  );
  
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}: ${response.statusText}`);
  }
  
  const content = await response.text();
  
  return {
    content,
    source: 'minio',
    metadata: {
      size_bytes: content.length,
    },
  };
}

/**
 * Download file directly from workspace via developer-agent.
 * This works if the workspace hasn't been cleaned up yet.
 */
async function downloadFromWorkspace(
  projectId: string,
  filePath: string
): Promise<FileDownloadResult> {
  const developerAgentUrl = process.env.NEXT_PUBLIC_DEVELOPER_AGENT_URL || 'http://localhost:8202';
  
  const response = await fetch(
    `${developerAgentUrl}/api/developer/${projectId}/workspace/${filePath}`,
    {
      headers: {
        'Accept': 'application/json',
      },
    }
  );
  
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}: ${response.statusText}`);
  }
  
  const data = await response.json();
  
  return {
    content: data.content,
    source: 'workspace',
    metadata: {
      size_bytes: data.size_bytes,
      encoding: data.encoding,
    },
  };
}

/**
 * Download file from GitHub raw content.
 * This is the most reliable source as files are permanently stored here.
 */
async function downloadFromGitHub(
  repo: string, // Format: "owner/repo"
  filePath: string,
  branch: string = 'main'
): Promise<FileDownloadResult> {
  // GitHub raw content URL format:
  // https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{path}
  const rawUrl = `https://raw.githubusercontent.com/${repo}/${branch}/${filePath}`;
  
  const response = await fetch(rawUrl, {
    headers: {
      'Accept': 'text/plain, */*',
    },
  });
  
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}: ${response.statusText}`);
  }
  
  const content = await response.text();
  
  return {
    content,
    source: 'github',
    metadata: {
      size_bytes: content.length,
      repository: repo,
      branch,
    },
  };
}
