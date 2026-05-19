"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

export default function ConfiguracionPage() {
  const router = useRouter();

  useEffect(() => {
    // Redirigir automáticamente a integraciones
    router.replace("/dashboard/configuracion/integraciones");
  }, [router]);

  return (
    <div className="flex items-center justify-center h-full">
      <p className="text-muted-foreground">Redirigiendo...</p>
    </div>
  );
}

