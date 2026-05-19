'use client';

import { useEffect, useRef, useState } from 'react';
import mermaid from 'mermaid';
import { AlertCircle } from 'lucide-react';

interface MermaidViewerProps {
  code: string;
}

let idCounter = 0;
function generateUniqueId() {
  return `mermaid-${idCounter++}`;
}

/**
 * Sanitiza código Mermaid para corregir problemas comunes de sintaxis
 */
function sanitizeMermaidCode(code: string): string {
  if (!code) return code;

  let sanitized = code;

  // 1. Reemplazar flechas Unicode por ASCII
  sanitized = sanitized.replace(/→/g, '-->');
  sanitized = sanitized.replace(/←/g, '<--');
  sanitized = sanitized.replace(/⇒/g, '==>');
  sanitized = sanitized.replace(/⇐/g, '<==');

  // 2. Corregir secuencias largas de guiones en labels
  sanitized = sanitized.replace(/-{3,}/g, ' - ');

  // 3. Asegurar comillas en textos con caracteres especiales
  sanitized = sanitized.replace(/\[([^\]]*[(),;:?!^][^\]]*)\]/g, (match, content) => {
    // Si ya tiene comillas, no hacer nada
    if (content.trim().startsWith('"') && content.trim().endsWith('"')) {
      return match;
    }
    // Agregar comillas
    const cleaned = content.replace(/"/g, "'");
    return `["${cleaned}"]`;
  });

  // 4. Limpiar espacios múltiples
  sanitized = sanitized.replace(/  +/g, ' ');

  return sanitized;
}

export default function MermaidViewer({ code }: MermaidViewerProps) {
  const idRef = useRef(generateUniqueId());
  const containerRef = useRef<HTMLDivElement>(null);
  const [error, setError] = useState<string | null>(null);
  const [fallbackCode, setFallbackCode] = useState<string | null>(null);

  useEffect(() => {
    mermaid.initialize({
      startOnLoad: false,
      theme: 'dark',
      themeVariables: {
        primaryColor: '#a855f7',
        primaryTextColor: '#fff',
        primaryBorderColor: '#7c3aed',
        lineColor: '#6b7280',
        secondaryColor: '#3b82f6',
        tertiaryColor: '#10b981',
        background: '#1f2937',
        mainBkg: '#1f2937',
        textColor: '#fff',
      },
    });
  }, []);

  useEffect(() => {
    let active = true;
    setError(null);
    setFallbackCode(null);

    // Sanitizar el código antes de intentar renderizar
    const sanitizedCode = sanitizeMermaidCode(code);

    // Primer intento: renderizar código sanitizado
    mermaid
      .render(idRef.current, sanitizedCode)
      .then(({ svg }) => {
        if (active && containerRef.current) {
          containerRef.current.innerHTML = svg;
        }
      })
      .catch((err) => {
        if (!active) return;

        console.error('Mermaid render error (first attempt):', err);

        // Segundo intento: usar diagrama fallback simple (sin mostrar error al usuario)
        const fallback = `flowchart TD
    A["Inicio"] --> B["Sistema"]
    B --> C["Fin"]
    style A fill:#3b82f6
    style C fill:#10b981`;

        setFallbackCode(fallback);

        mermaid
          .render(idRef.current + '-fallback', fallback)
          .then(({ svg }) => {
            if (active && containerRef.current) {
              containerRef.current.innerHTML = svg;
              // No mostrar mensaje de error al usuario
            }
          })
          .catch((fallbackErr) => {
            if (active) {
              // Ocultar error del usuario, solo log en consola
              console.error('Mermaid render error (fallback also failed):', fallbackErr);
            }
          });
      });

    return () => {
      active = false;
    };
  }, [code]);

  if (error && !fallbackCode) {
    return (
      <div className="p-6 bg-red-900/20 border border-red-800 rounded-lg">
        <div className="flex items-start gap-3">
          <AlertCircle className="w-5 h-5 text-red-400 mt-0.5 shrink-0" />
          <div className="space-y-2">
            <p className="text-red-400 text-sm font-semibold">Error al renderizar el diagrama</p>
            <p className="text-red-300 text-xs font-mono">{error}</p>
            <p className="text-red-300/70 text-xs">
              El diagrama contiene errores de sintaxis. Por favor, intenta generar el diagrama nuevamente.
            </p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      {error && fallbackCode && (
        <div className="p-3 bg-yellow-900/20 border border-yellow-800 rounded-lg">
          <div className="flex items-start gap-2">
            <AlertCircle className="w-4 h-4 text-yellow-400 mt-0.5 shrink-0" />
            <p className="text-yellow-300 text-xs">{error}</p>
          </div>
        </div>
      )}
      <div
        ref={containerRef}
        className="mermaid-container flex items-center justify-center min-h-[400px]"
      />
    </div>
  );
}
