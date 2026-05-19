/**
 * API utilities for the frontend
 */

/**
 * Get the client-side API base URL
 * In the browser, this will use the environment variable or default to /api
 * Automatically ensures HTTPS when page is loaded over HTTPS (prevents Mixed Content errors)
 */
export function getClientApiBaseUrl(baseUrl?: string): string {
  if (baseUrl) {
    return baseUrl;
  }
  
  // If running in the browser, use the environment variable or detect from window.location
  if (typeof window !== 'undefined') {
    const envUrl = process.env.NEXT_PUBLIC_API_URL;
    const currentProtocol = window.location.protocol;
    const currentOrigin = window.location.origin;
    
    if (envUrl) {
      try {
        // Parse the environment URL
        const url = new URL(envUrl);
        
        // If page is HTTPS, force API URL to HTTPS (prevents Mixed Content)
        if (currentProtocol === 'https:' && url.protocol === 'http:') {
          url.protocol = 'https:';
          return url.toString().replace(/\/$/, ''); // Remove trailing slash
        }
        
        return envUrl.replace(/\/$/, ''); // Remove trailing slash
      } catch (e) {
        // If URL parsing fails, fall back to current origin
        console.warn('Invalid NEXT_PUBLIC_API_URL, using current origin:', envUrl);
        return currentOrigin;
      }
    }
    
    // No env URL: use same origin as the page (relative URL)
    // This automatically uses HTTPS if page is HTTPS
    return currentOrigin;
  }
  
  // If running on the server, use the internal service URL
  return process.env.API_URL || 'http://rest-api:8000';
}

/**
 * Get the server-side API base URL
 * This is used for server-side requests (SSR, API routes)
 */
export function getServerApiBaseUrl(): string {
  return process.env.API_URL || 'http://rest-api:8000';
}

