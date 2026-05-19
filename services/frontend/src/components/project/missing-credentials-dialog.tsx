"use client";

import { useRouter } from "next/navigation";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { AlertCircle, Settings, Key } from "lucide-react";

interface MissingCredentialsDialogProps {
  isOpen: boolean;
  onClose: () => void;
  missingCredentials: string[]; // Lista de credenciales faltantes: ['github', 'jira', 'confluence']
}

export function MissingCredentialsDialog({
  isOpen,
  onClose,
  missingCredentials,
}: MissingCredentialsDialogProps) {
  const router = useRouter();

  const handleGoToSettings = () => {
    onClose();
    router.push("/dashboard/configuracion/integraciones");
  };

  const getCredentialName = (type: string): string => {
    const names: Record<string, string> = {
      github: "GitHub",
      jira: "Jira",
      confluence: "Confluence",
    };
    return names[type] || type;
  };

  const getCredentialDescription = (type: string): string => {
    const descriptions: Record<string, string> = {
      github: "Necesario para crear repositorios y gestionar código del proyecto en GitHub.",
      jira: "Necesario para crear y gestionar issues, epics y sprints en Jira.",
      confluence: "Necesario para crear y actualizar páginas de documentación en Confluence.",
    };
    return descriptions[type] || "";
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-[500px]">
        <DialogHeader>
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-full bg-yellow-500/10">
              <AlertCircle className="h-5 w-5 text-yellow-500" />
            </div>
            <div>
              <DialogTitle className="text-lg font-semibold">
                Credenciales Requeridas
              </DialogTitle>
              <DialogDescription className="text-sm text-muted-foreground mt-1">
                Para crear un proyecto, necesitas configurar las siguientes credenciales MCP
              </DialogDescription>
            </div>
          </div>
        </DialogHeader>

        <div className="space-y-3 py-4">
          {missingCredentials.map((credential) => (
            <div
              key={credential}
              className="flex items-start gap-3 p-3 rounded-lg border border-border bg-muted/30"
            >
              <Key className="h-5 w-5 text-muted-foreground mt-0.5 flex-shrink-0" />
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-foreground">
                  {getCredentialName(credential)}
                </p>
                <p className="text-xs text-muted-foreground mt-1">
                  {getCredentialDescription(credential)}
                </p>
              </div>
            </div>
          ))}
        </div>

        <DialogFooter className="flex-col sm:flex-row gap-2">
          <Button
            type="button"
            variant="outline"
            onClick={onClose}
            className="w-full sm:w-auto"
          >
            Cancelar
          </Button>
          <Button
            type="button"
            onClick={handleGoToSettings}
            className="w-full sm:w-auto"
          >
            <Settings className="h-4 w-4 mr-2" />
            Ir a Configuración
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

