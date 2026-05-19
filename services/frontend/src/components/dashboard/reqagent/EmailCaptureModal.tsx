"use client";

import { useEffect, useState } from 'react';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from '@/components/ui/dialog';
import { Mail, AlertCircle, ArrowRight } from 'lucide-react';

interface EmailCapturModalProps {
  isOpen: boolean;
  onEmailSubmit: (email: string) => void;
  onClose: () => void;
}

export function EmailCaptureModal({
  isOpen,
  onEmailSubmit,
  onClose,
}: EmailCapturModalProps) {
  const [email, setEmail] = useState('');
  const [emailError, setEmailError] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  // Validar que el email tenga un formato correcto con dominio válido
  const validateEmail = (value: string) => {
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!value) {
      setEmailError('El correo electrónico es requerido');
      return false;
    }
    if (!emailRegex.test(value)) {
      setEmailError('Por favor ingresa un correo electrónico válido con dominio');
      return false;
    }
    setEmailError('');
    return true;
  };

  // Verificar si el email es válido para habilitar el botón
  const isValidEmail = (value: string): boolean => {
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return value.length > 0 && emailRegex.test(value);
  };

  const handleEmailChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const value = e.target.value;
    setEmail(value);
    // Validar en tiempo real mientras el usuario escribe
    if (value.length > 0) {
      const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
      if (!emailRegex.test(value)) {
        // Si es un email incompleto pero tiene @ y está escribiendo, no mostrar error
        if (value.includes('@') && !value.includes('.')) {
          setEmailError('');
        } else if (!value.includes('@')) {
          setEmailError('');
        } else {
          setEmailError('Por favor ingresa un correo electrónico válido con dominio');
        }
      } else {
        setEmailError('');
      }
    } else {
      setEmailError('');
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    
    if (!validateEmail(email)) {
      return;
    }

    setIsLoading(true);
    // Simular pequeño delay para feedback visual
    setTimeout(() => {
      onEmailSubmit(email);
      setEmail('');
      setEmailError('');
      setIsLoading(false);
    }, 300);
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !isLoading && email && !emailError) {
      handleSubmit(e as any);
    }
  };

  if (!isOpen) return null;

  return (
    <Dialog open={isOpen} onOpenChange={() => {}}>
      <DialogContent 
        className="sm:max-w-md [&>button]:hidden" 
        onInteractOutside={(e) => e.preventDefault()}
      >
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2 text-lg">
            <Mail className="w-5 h-5 text-blue-600" />
            <span>Información para Notificaciones</span>
          </DialogTitle>
          <DialogDescription className="pt-4">
            <div className="space-y-4">
              {/* Mensaje explicativo */}
              <div className="flex items-start gap-3 p-3 rounded-lg bg-blue-50 dark:bg-blue-950 border border-blue-200 dark:border-blue-800">
                <AlertCircle className="w-4 h-4 mt-0.5 text-blue-600 dark:text-blue-400 flex-shrink-0" />
                <p className="text-sm text-foreground leading-relaxed">
                  Se va a generar el código del proyecto. Te enviaremos las <strong>notificaciones del progreso</strong> y el <strong>link del repositorio</strong> al correo electrónico que registres.
                </p>
              </div>

              {/* Input de email */}
              <form onSubmit={handleSubmit} className="space-y-3">
                <div className="space-y-2">
                  <label htmlFor="email" className="text-sm font-medium">
                    Correo Electrónico
                  </label>
                  <div className="relative">
                    <Mail className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground pointer-events-none" />
                    <input
                      id="email"
                      type="email"
                      value={email}
                      onChange={handleEmailChange}
                      onKeyPress={handleKeyPress}
                      placeholder="tu@correo.com"
                      disabled={isLoading}
                      className={`w-full pl-10 pr-3 py-2.5 rounded-lg border text-sm transition-colors
                        ${emailError 
                          ? 'border-red-500 focus:outline-none focus:ring-2 focus:ring-red-500/20' 
                          : 'border-input focus:outline-none focus:ring-2 focus:ring-primary/20'
                        }
                        disabled:opacity-50 disabled:cursor-not-allowed
                        bg-background`}
                      autoComplete="email"
                      autoFocus
                    />
                  </div>
                  {emailError && (
                    <p className="text-xs text-red-600 dark:text-red-400 mt-1 flex items-center gap-1">
                      <AlertCircle className="w-3 h-3" />
                      {emailError}
                    </p>
                  )}
                </div>

                {/* Botón Siguiente */}
                <button
                  type="submit"
                  disabled={isLoading || !isValidEmail(email)}
                  className="w-full py-2.5 px-4 rounded-lg bg-primary text-primary-foreground font-medium text-sm
                    hover:bg-primary/90 disabled:opacity-50 disabled:cursor-not-allowed
                    transition-colors duration-200 flex items-center justify-center gap-2"
                >
                  {isLoading ? (
                    <>
                      <div className="w-4 h-4 border-2 border-current border-t-transparent rounded-full animate-spin" />
                      Procesando...
                    </>
                  ) : (
                    <>
                      Siguiente
                      <ArrowRight className="w-4 h-4" />
                    </>
                  )}
                </button>
              </form>

              {/* Nota de privacidad */}
              <p className="text-xs text-muted-foreground text-center pt-2">
                Usaremos este correo solo para enviarte notificaciones del proyecto
              </p>
            </div>
          </DialogDescription>
        </DialogHeader>
      </DialogContent>
    </Dialog>
  );
}
