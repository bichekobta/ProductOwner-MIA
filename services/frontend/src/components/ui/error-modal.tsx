import React from 'react';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from './dialog';
import { Button } from './button';
import { AlertCircle, Zap } from 'lucide-react';

interface ErrorModalProps {
  open: boolean;
  onClose: () => void;
  errorCode?: string;
  errorType?: string;
  title?: string;
  message: string;
  details?: Record<string, any>;
}

export const ErrorModal: React.FC<ErrorModalProps> = ({
  open,
  onClose,
  errorCode,
  errorType,
  title,
  message,
  details,
}) => {
  // Determinar icono y estilo según el tipo de error
  const isQuotaError = errorCode === 'QUOTA_EXCEEDED';
  const IconComponent = isQuotaError ? Zap : AlertCircle;
  const iconColor = isQuotaError ? 'text-amber-500' : 'text-red-500';

  const defaultTitle = isQuotaError ? '⚡ Cuota Excedida' : '❌ Error en el Procesamiento';

  return (
    <Dialog open={open} onOpenChange={onClose}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <div className="flex items-center gap-3">
            <IconComponent className={`w-6 h-6 ${iconColor}`} />
            <DialogTitle>{title || defaultTitle}</DialogTitle>
          </div>
        </DialogHeader>

        <DialogDescription className="space-y-4">
          {/* Mensaje principal */}
          <div className={`p-3 rounded-lg ${isQuotaError ? 'bg-amber-50 text-amber-900' : 'bg-red-50 text-red-900'}`}>
            <p className="text-sm font-medium leading-relaxed">{message}</p>
          </div>

          {/* Detalles adicionales si existen */}
          {details && Object.keys(details).length > 0 && (
            <div className="bg-gray-50 p-3 rounded-lg border border-gray-200">
              <p className="text-xs font-semibold text-gray-700 mb-2">Detalles:</p>
              <ul className="text-xs text-gray-600 space-y-1">
                {Object.entries(details).map(([key, value]) => (
                  <li key={key} className="flex justify-between">
                    <span className="font-mono text-gray-500">{key}:</span>
                    <span className="text-gray-700">{String(value)}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Acciones recomendadas */}
          {isQuotaError && (
            <div className="bg-blue-50 p-3 rounded-lg border border-blue-200">
              <p className="text-xs font-semibold text-blue-900 mb-2">💡 Pasos recomendados:</p>
              <ol className="text-xs text-blue-800 space-y-1 list-decimal list-inside">
                <li>Verifica tu plan de facturación en Codex</li>
                <li>Aumenta tu límite de cuota si lo requieres</li>
                <li>Intenta nuevamente después de actualizar tu plan</li>
              </ol>
            </div>
          )}

          {/* Código de error */}
          {errorCode && (
            <div className="text-xs text-gray-500 font-mono bg-gray-100 p-2 rounded">
              Código: {errorCode}
            </div>
          )}
        </DialogDescription>

        {/* Botones de acción */}
        <div className="flex gap-3 justify-end pt-4">
          {isQuotaError && (
            <Button
              variant="outline"
              onClick={() => window.open('https://dashboard.codex.ai/billing', '_blank')}
              className="text-sm"
            >
              Ver Plan Codex
            </Button>
          )}
          <Button onClick={onClose} className="text-sm">
            {isQuotaError ? 'Entendido' : 'Cerrar'}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
};

export default ErrorModal;
