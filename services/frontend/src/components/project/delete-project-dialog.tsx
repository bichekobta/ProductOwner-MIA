"use client";

import { useState } from "react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { AlertCircle, Loader2 } from "lucide-react";

interface DeleteProjectDialogProps {
  isOpen: boolean;
  projectName: string;
  isDeleting?: boolean;
  onConfirm: () => Promise<void>;
  onCancel: () => void;
}

export function DeleteProjectDialog({
  isOpen,
  projectName,
  isDeleting = false,
  onConfirm,
  onCancel,
}: DeleteProjectDialogProps) {
  const [isLoading, setIsLoading] = useState(false);

  const handleConfirm = async () => {
    setIsLoading(true);
    try {
      await onConfirm();
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <Dialog open={isOpen} onOpenChange={(open) => !open && onCancel()}>
      <DialogContent className="sm:max-w-[425px]">
        <DialogHeader>
          <div className="flex items-center gap-3">
            <AlertCircle className="h-6 w-6 text-destructive" />
            <div>
              <DialogTitle className="text-destructive">Eliminar Proyecto</DialogTitle>
              <DialogDescription className="text-sm text-muted-foreground mt-1">
                Esta acción no se puede deshacer
              </DialogDescription>
            </div>
          </div>
        </DialogHeader>

        <div className="space-y-4 py-4">
          <div className="bg-destructive/10 border border-destructive/20 rounded-lg p-4">
            <p className="text-sm text-foreground font-semibold mb-2">
              ¿Estás seguro de que quieres eliminar este proyecto?
            </p>
            <p className="text-sm text-muted-foreground mb-3">
              El proyecto <span className="font-semibold text-foreground">"{projectName}"</span> será eliminado permanentemente.
            </p>
            <div className="space-y-2 text-sm text-muted-foreground">
              <p className="font-semibold text-foreground">Se eliminarán los siguientes recursos:</p>
              <ul className="list-disc list-inside space-y-1 pl-1">
                <li>Proyecto en Jira</li>
                <li>Espacio en Confluence</li>
                <li>Repositorio en GitHub</li>
              </ul>
            </div>
          </div>

          <div className="bg-amber-50 dark:bg-amber-950/20 border border-amber-200 dark:border-amber-900/30 rounded-lg p-4">
            <p className="text-sm text-amber-900 dark:text-amber-200">
              ⚠️ No podrás recuperar este proyecto una vez eliminado.
            </p>
          </div>
        </div>

        <DialogFooter className="flex gap-2">
          <Button
            variant="outline"
            onClick={onCancel}
            disabled={isLoading || isDeleting}
          >
            Cancelar
          </Button>
          <Button
            variant="destructive"
            onClick={handleConfirm}
            disabled={isLoading || isDeleting}
          >
            {isLoading || isDeleting ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Eliminando...
              </>
            ) : (
              "Sí, eliminar proyecto"
            )}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
