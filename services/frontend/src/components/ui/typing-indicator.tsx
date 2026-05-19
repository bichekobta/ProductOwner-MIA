import { motion } from "framer-motion";
import { cn } from "@/lib/utils";

interface TypingIndicatorProps {
  className?: string;
  agentName?: string;
}

export function TypingIndicator({ className, agentName = "Agente" }: TypingIndicatorProps) {
  // Normalizar nombre para PO
  let displayName = agentName;
  if (agentName?.toLowerCase() === 'pmo' || agentName?.toLowerCase() === 'owner (pmo)') {
    displayName = 'PO';
  }
  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -10 }}
      transition={{ duration: 0.2 }}
      className={cn(
        "flex items-start gap-3 w-full",
        className
      )}
    >
      <div className="rounded-lg px-4 py-3 bg-muted text-foreground border border-border/50 border-l-2 border-l-yellow-400/30 max-w-[80px]">
        <div className="flex items-center gap-1.5">
          <motion.div
            className="w-2 h-2 rounded-full bg-yellow-400"
            animate={{
              scale: [1, 1.2, 1],
              opacity: [0.5, 1, 0.5],
            }}
            transition={{
              duration: 1,
              repeat: Infinity,
              delay: 0,
            }}
          />
          <motion.div
            className="w-2 h-2 rounded-full bg-yellow-400"
            animate={{
              scale: [1, 1.2, 1],
              opacity: [0.5, 1, 0.5],
            }}
            transition={{
              duration: 1,
              repeat: Infinity,
              delay: 0.2,
            }}
          />
          <motion.div
            className="w-2 h-2 rounded-full bg-yellow-400"
            animate={{
              scale: [1, 1.2, 1],
              opacity: [0.5, 1, 0.5],
            }}
            transition={{
              duration: 1,
              repeat: Infinity,
              delay: 0.4,
            }}
          />
        </div>
      </div>
      <motion.span
        className="text-xs text-muted-foreground mt-1"
        animate={{ opacity: [0.5, 1, 0.5] }}
        transition={{ duration: 1.5, repeat: Infinity }}
      >
        {displayName} está escribiendo...
      </motion.span>
    </motion.div>
  );
}
