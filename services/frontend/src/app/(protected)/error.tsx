'use client';

import { useEffect } from 'react';
import { Button } from '@/components/ui/button';
import { AlertCircle, RefreshCw } from 'lucide-react';

export default function Error({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    // Log error to error reporting service (Sentry, etc.)
    console.error('Error boundary caught:', error);
  }, [error]);

  return (
    <div className="flex h-screen items-center justify-center p-4">
      <div className="text-center space-y-6 max-w-md">
        <div className="flex justify-center">
          <div className="h-16 w-16 rounded-full bg-destructive/10 flex items-center justify-center">
            <AlertCircle className="h-8 w-8 text-destructive" />
          </div>
        </div>
        
        <div className="space-y-2">
          <h2 className="text-2xl font-bold">Algo salió mal</h2>
          <p className="text-sm text-muted-foreground">
            Ha ocurrido un error inesperado. Por favor, intenta nuevamente.
          </p>
        </div>

        <div className="space-y-4">
          <Button
            onClick={reset}
            className="w-full sm:w-auto"
            size="lg"
          >
            <RefreshCw className="mr-2 h-4 w-4" />
            Reintentar
          </Button>

          {error.digest && (
            <p className="text-xs text-muted-foreground">
              Error ID: {error.digest}
            </p>
          )}
        </div>

        {process.env.NODE_ENV === 'development' && (
          <details className="text-left mt-8 p-4 bg-muted rounded-lg">
            <summary className="cursor-pointer text-sm font-medium">
              Detalles del error (dev only)
            </summary>
            <pre className="mt-2 text-xs overflow-auto">
              {error.stack}
            </pre>
          </details>
        )}
      </div>
    </div>
  );
}
