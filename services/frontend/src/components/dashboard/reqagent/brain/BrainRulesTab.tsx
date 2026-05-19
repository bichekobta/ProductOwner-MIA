'use client';

import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';

interface BrainRulesTabProps {
  globalRules: string;
  onRulesChange: (rules: string) => void;
  onSaveRules: () => void;
}

export default function BrainRulesTab({
  globalRules,
  onRulesChange,
  onSaveRules
}: BrainRulesTabProps) {
  return (
    <div className="flex-1 flex flex-col px-6 py-4">
      <p className="text-sm text-muted-foreground mb-4">
        Reglas globales que los agentes deben seguir siempre
      </p>
      <Textarea
        placeholder="Escribe las reglas o instrucciones que los agentes deben seguir..."
        className="flex-1 resize-none"
        value={globalRules}
        onChange={(e) => onRulesChange(e.target.value)}
      />
      <Button className="mt-4 w-full" variant="default" onClick={onSaveRules}>
        Guardar Reglas
      </Button>
    </div>
  );
}
