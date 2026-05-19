import * as React from "react"
import { cn } from "@/lib/utils"
import { Button } from "./button"
import { Paperclip, Send, Loader2 } from "lucide-react"

interface ChatInputProps extends React.ComponentProps<"textarea"> {
  onSend?: () => void
  onAttach?: () => void
  showActions?: boolean
  sendDisabled?: boolean
}

const ChatInput = React.forwardRef<HTMLTextAreaElement, ChatInputProps>(
  ({ 
    className, 
    onSend, 
    onAttach, 
    showActions = true,
    sendDisabled = false,
    ...props 
  }, ref) => {
    const [isFocused, setIsFocused] = React.useState(false)

    const handleKeyPress = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault()
        // Solo enviar si no está deshabilitado
        if (!sendDisabled) {
          onSend?.()
        }
      }
    }

    return (
      <div className="relative">
        {/* Input principal */}
        <div
          className={cn(
            "relative flex flex-col gap-3 p-3 rounded-lg border transition-all duration-300",
            "bg-muted/20 border-border/40 backdrop-blur-md",
            "hover:bg-muted/30 hover:border-border/60",
            isFocused && "border-primary/60 bg-muted/40 shadow-xl shadow-primary/10 ring-1 ring-primary/20",
            "h-auto max-h-64",
            className
          )}
        >
          {/* Textarea - Ocupa todo el ancho */}
          <textarea
            ref={ref}
            onFocus={() => setIsFocused(true)}
            onBlur={() => setIsFocused(false)}
            onKeyPress={handleKeyPress}
            aria-label="Escribe tu mensaje aquí"
            aria-multiline="true"
            className={cn(
              "w-full resize-none bg-transparent border-0 outline-none",
              "placeholder:text-muted-foreground/50 text-foreground",
              "min-h-[40px] max-h-[200px] px-0",
              "text-sm leading-relaxed font-medium",
              "transition-all duration-200",
              "scrollbar-thin scrollbar-track-transparent scrollbar-thumb-muted-foreground/20 scrollbar-thumb-rounded-full",
              "hover:scrollbar-thumb-muted-foreground/30",
              "[&::-webkit-scrollbar]:w-2 [&::-webkit-scrollbar-track]:bg-transparent [&::-webkit-scrollbar-thumb]:bg-muted-foreground/20 [&::-webkit-scrollbar-thumb]:rounded-full [&::-webkit-scrollbar-thumb]:hover:bg-muted-foreground/30",
              props.disabled && "cursor-not-allowed opacity-60"
            )}
            rows={1}
            {...props}
          />

          {/* Fila inferior con botones */}
          <div className="flex items-center justify-between">
            {/* Botones de acción izquierda */}
            {showActions && (
              <div className="flex items-center gap-1">
                <Button
                  variant="ghost"
                  size="icon"
                  onClick={onAttach}
                  className="h-9 w-9 rounded-lg hover:bg-muted-foreground/10 transition-all duration-200 hover:scale-105"
                  title="Adjuntar archivo"
                  aria-label="Adjuntar archivo al mensaje"
                >
                  <Paperclip className="h-4 w-4" />
                  <span className="sr-only">Adjuntar archivo</span>
                </Button>
              </div>
            )}

            {/* Botón de envío */}
            <Button
              onClick={onSend}
              disabled={sendDisabled}
              size="icon"
              className={cn(
                "h-10 w-10 rounded-lg transition-all duration-300",
                sendDisabled 
                  ? "bg-muted text-muted-foreground cursor-not-allowed hover:scale-100"
                  : "gradient-yellow text-black shadow-lg shadow-yellow-400/40 hover:shadow-xl hover:shadow-yellow-400/60 hover:scale-110 ring-2 ring-yellow-400/30 hover:ring-yellow-400/50",
                "active:scale-95"
              )}
              title={sendDisabled ? "Esperando respuesta..." : "Enviar mensaje"}
              aria-label={sendDisabled ? "Esperando respuesta del agente" : "Enviar mensaje al agente"}
              aria-disabled={sendDisabled}
            >
              {sendDisabled ? (
                <Loader2 className="h-5 w-5 animate-spin text-yellow-400" />
              ) : (
                <Send className="h-5 w-5" />
              )}
              <span className="sr-only">{sendDisabled ? "Esperando..." : "Enviar"}</span>
            </Button>
          </div>
        </div>
      </div>
    )
  }
)

ChatInput.displayName = "ChatInput"

export { ChatInput }
