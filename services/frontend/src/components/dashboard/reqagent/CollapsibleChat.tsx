'use client';

import { useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { ChevronRight, ChevronLeft, Paperclip, AlertTriangle, ExternalLink } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import { Button } from '@/components/ui/button';
import { ChatInput } from '@/components/ui/chat-input';
import { AttachedFilesDropdown } from '@/components/ui/attached-files-dropdown';
import { AgentTypingIndicator } from '@/components/ui/agent-typing-indicator';
import { MessageAttachments } from '@/components/ui/message-attachments';
import { cn } from '@/lib/utils';
import { cleanMarkdownResponse } from '@/lib/utils/markdown-cleaner';
import { AgentType, AgentMessage, AgentStatusType, AttachedFile } from '@/types/agent-types';

interface CollapsibleChatProps {
  activeAgent: AgentType;
  messages: AgentMessage[];
  attachedFiles: AttachedFile[];
  isTyping: boolean;
  isChatCollapsed: boolean;
  status: AgentStatusType;
  isDisabled?: boolean; // 🔥 Nueva prop para deshabilitar input cuando la fase está completa
  onToggleCollapse: () => void;
  onSendMessage: (content: string, files?: File[]) => void;
  onRemoveFile: (fileId: string) => void;
  onFilesDrop: (files: File[]) => void;
  getRootProps: () => any;
  getInputProps: () => any;
  isDragActive: boolean;
}

export default function CollapsibleChat({
  activeAgent,
  messages,
  attachedFiles,
  isTyping,
  isChatCollapsed,
  status,
  isDisabled = false, // 🔥 Default a false si no se pasa
  onToggleCollapse,
  onSendMessage,
  onRemoveFile,
  onFilesDrop,
  getRootProps,
  getInputProps,
  isDragActive
}: CollapsibleChatProps) {
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const scrollAreaRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Auto-scroll cuando llegan nuevos mensajes
  useEffect(() => {
    if (messagesEndRef.current) {
      messagesEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages]);

  // Filtrar mensajes del agente activo (solo los que van al chat)
  const agentMessages = messages.filter(
    msg => msg.agent === activeAgent && msg.targetArea === 'chat'
  );

  // Formatear tamaño de archivo
  const formatFileSize = (bytes: number): string => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  // Manejar envío de mensaje
  const handleSend = () => {
    const content = textareaRef.current?.value || '';
    if (!content.trim() && attachedFiles.length === 0) return;

    if (attachedFiles.length > 0) {
      onSendMessage(content, attachedFiles.map(f => f.file));
    } else {
      onSendMessage(content);
    }

    // Limpiar textarea
    if (textareaRef.current) {
      textareaRef.current.value = '';
    }
  };

  // Manejar adjuntar archivos
  const handleAttach = () => {
    // 🔥 No permitir adjuntar archivos si la fase está completa
    if (isDisabled) {
      return;
    }
    
    // Validar máximo de archivos
    if (attachedFiles.length >= 3) {
      alert('❌ Ya has alcanzado el máximo de 3 archivos adjuntos. Elimina uno antes de agregar otro.');
      return;
    }

    const input = document.createElement('input');
    input.type = 'file';
    input.multiple = true;
    input.accept = '.pdf,.doc,.docx,.txt,.md,.png,.jpg,.jpeg,.gif,.webp,.bmp,.tiff,.tif';
    input.onchange = (e) => {
      const files = Array.from((e.target as HTMLInputElement).files || []);

      // Validar formato de archivos
      const MAX_SIZE = 100 * 1024 * 1024; // 100MB
      const allowedTypes = ['.pdf', '.doc', '.docx', '.txt', '.md', '.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.tiff', '.tif'];
      const allowedMimeTypes = [
        'application/pdf',
        'application/msword',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        'text/plain',
        'text/markdown',
        'image/png',
        'image/jpeg',
        'image/jpg',
        'image/gif',
        'image/webp',
        'image/bmp',
        'image/tiff'
      ];
      
      const validFiles: File[] = [];
      const errors: string[] = [];
      
      files.forEach((file) => {
        // Validar formato
        const fileExtension = '.' + file.name.split('.').pop()?.toLowerCase();
        const isValidType = allowedTypes.includes(fileExtension) || 
                           allowedMimeTypes.includes(file.type);
        
        if (!isValidType) {
          errors.push(`"${file.name}" no es un formato válido. Solo se permiten PDF, DOC, DOCX, TXT, MD e imágenes (PNG, JPG, GIF, WEBP, BMP, TIFF).`);
          return;
        }
        
        // Validar tamaño
        if (file.size > MAX_SIZE) {
          errors.push(`"${file.name}" excede el tamaño máximo de 100MB.`);
          return;
        }
        
        validFiles.push(file);
      });
      
      // Validar cantidad total de archivos
      const totalFiles = attachedFiles.length + validFiles.length;
      if (totalFiles > 3) {
        const remaining = 3 - attachedFiles.length;
        alert(`❌ Solo puedes adjuntar ${remaining} archivo(s) más. El máximo es 3 archivos.`);
        return;
      }
      
      // Mostrar errores si los hay
      if (errors.length > 0) {
        alert('❌ Errores al adjuntar archivos:\n\n' + errors.join('\n'));
        return;
      }
      
      // Agregar archivos válidos
      if (validFiles.length > 0) {
        onFilesDrop(validFiles);
      }
    };
    input.click();
  };

  // Determinar si el mensaje es del usuario
  const isUserMessage = (msg: AgentMessage): boolean => {
    // 🔥 Usar data.isUser si está disponible (más confiable)
    if (msg.data?.isUser !== undefined) {
      return msg.data.isUser === true;
    }
    // Fallback: usar lógica del evento
    return !msg.event.includes('architect.') && 
           !msg.event.includes('developer.') && 
           !msg.event.includes('pm.') &&
           msg.event !== 'pm.typing' &&
           msg.event !== 'agent.message';
  };

  return (
    <>
      {/* BOTÓN TOGGLE CHAT - Siempre visible, altura 100% */}
      <Button
        onClick={onToggleCollapse}
        variant="ghost"
        size="icon"
        className="h-full w-10 rounded-none border-l border-border hover:bg-accent transition-colors shrink-0"
        title={isChatCollapsed ? 'Expandir chat' : 'Contraer chat'}
      >
        {isChatCollapsed ? (
          <ChevronLeft className="w-5 h-5 text-muted-foreground" />
        ) : (
          <ChevronRight className="w-5 h-5 text-muted-foreground" />
        )}
      </Button>

      {/* PANEL DE CHAT - Animado con altura 100% del contenedor padre */}
      <AnimatePresence mode="wait">
        {!isChatCollapsed && (
          <motion.div
            initial={{ width: 0, opacity: 0 }}
            animate={{ width: '600px', opacity: 1 }}
            exit={{ width: 0, opacity: 0 }}
            transition={{ duration: 0.3, ease: 'easeInOut' }}
            className="flex flex-col h-full border-l border-border bg-card overflow-hidden"
          >
            {/* Header del Chat - Altura fija */}
            <div className="px-4 py-3 border-b border-border bg-muted/30 shrink-0">
              <h3 className="font-semibold text-sm text-foreground">
                {activeAgent === 'pm' ? 'Chat con PO' : `Chat con ${activeAgent.toUpperCase()}`}
              </h3>
            </div>

            {/* Área de Mensajes - Flexible con scroll interno */}
            <div className="flex-1 relative overflow-hidden" {...(!isDisabled ? getRootProps() : {})}>
              {!isDisabled && <input {...getInputProps()} />}

              {/* Zona de Drop de Archivos */}
              {isDragActive && !isDisabled && (
                <div className="absolute inset-0 z-50 flex items-center justify-center bg-background/95 backdrop-blur-sm border-2 border-dashed border-primary rounded-lg">
                  <div className="text-center space-y-2">
                    <Paperclip className="w-12 h-12 mx-auto text-primary" />
                    <p className="text-sm font-medium text-foreground">
                      Arrastra y suelta documentos para adjuntarlos al chat
                    </p>
                    <p className="text-xs text-muted-foreground">
                      Formatos soportados: PDF, DOC, DOCX, TXT, MD, PNG, JPG, GIF, WEBP, BMP, TIFF (máx. 100MB cada uno, hasta 3 archivos)
                    </p>
                  </div>
                </div>
              )}

              {/* ScrollArea con mensajes */}
              <div 
                ref={scrollAreaRef} 
                className="h-full overflow-y-auto overflow-x-hidden px-3 py-4 scrollbar-thin scrollbar-track-transparent scrollbar-thumb-muted-foreground/20 hover:scrollbar-thumb-muted-foreground/40"
              >
                <div className="space-y-4 w-full">
                  {agentMessages.length === 0 ? (
                    <div className="flex items-center justify-center h-full py-12">
                      <div className="text-center space-y-2">
                        <p className="text-sm font-medium text-foreground">
                          Inicia una conversación
                        </p>
                        <p className="text-xs text-muted-foreground max-w-xs">
                          Escribe un mensaje en el área de abajo para comenzar a chatear con el asistente {activeAgent.toUpperCase()}.
                        </p>
                      </div>
                    </div>
                  ) : (
                    agentMessages.map((message) => {
                      const isUser = isUserMessage(message);
                      return (
                        <div
                          key={message.id}
                          className={`flex w-full ${isUser ? 'justify-end' : 'justify-start'}`}
                        >
                          <div
                            className={`max-w-[90%] min-w-0 rounded-lg px-3 py-2 overflow-hidden ${
                              isUser
                                ? 'bg-primary text-primary-foreground'
                                : 'bg-muted text-foreground'
                            }`}
                            style={{ wordBreak: 'break-word', overflowWrap: 'anywhere' }}
                          >
                            {/* Archivos adjuntos (mostrar antes del contenido) */}
                            {message.attachedFiles && message.attachedFiles.length > 0 && (
                              <MessageAttachments
                                files={message.attachedFiles}
                                isUser={isUser}
                                formatFileSize={formatFileSize}
                              />
                            )}
                            
                            {/* Contenido del mensaje con soporte para Markdown */}
                            {message.content && (
                              <div
                                className={cn(
                                  'text-sm break-words overflow-wrap-anywhere prose prose-sm max-w-none',
                                  'word-break-break-word hyphens-auto',
                                  !isUser && 'prose-invert dark:prose-invert'
                                )}
                                style={{ overflowWrap: 'anywhere', wordBreak: 'break-word' }}
                              >
                                <ReactMarkdown
                                  components={{
                                    p: ({ children }) => <p className="mb-2 last:mb-0 break-words">{children}</p>,
                                    strong: ({ children }) => <strong className="font-semibold text-foreground break-words">{children}</strong>,
                                    em: ({ children }) => <em className="italic break-words">{children}</em>,
                                    ul: ({ children }) => <ul className="list-disc list-inside mb-2 space-y-1 break-words">{children}</ul>,
                                    ol: ({ children }) => <ol className="list-decimal list-inside mb-2 space-y-1 break-words">{children}</ol>,
                                    li: ({ children }) => <li className="ml-2 break-words">{children}</li>,
                                    a: ({ href, children }) => (
                                      <a 
                                        href={href} 
                                        target="_blank" 
                                        rel="noopener noreferrer"
                                        className={cn(
                                          "inline-flex items-center gap-1 underline hover:no-underline break-words transition-opacity hover:opacity-80",
                                          isUser ? "text-primary-foreground" : "text-blue-500 dark:text-blue-400"
                                        )}
                                      >
                                        {children}
                                        <ExternalLink className="w-3 h-3 inline-block" />
                                      </a>
                                    ),
                                    code: ({ children, className }) => {
                                      const isInline = !className;
                                      return isInline ? (
                                        <code className="bg-muted px-1 py-0.5 rounded text-xs font-mono break-all">{children}</code>
                                      ) : (
                                        <code className="block bg-muted p-2 rounded text-xs font-mono overflow-x-auto break-words">{children}</code>
                                      );
                                    },
                                    h1: ({ children }) => <h1 className="text-lg font-bold mb-2 mt-3 first:mt-0">{children}</h1>,
                                    h2: ({ children }) => <h2 className="text-base font-bold mb-2 mt-3 first:mt-0">{children}</h2>,
                                    h3: ({ children }) => <h3 className="text-sm font-semibold mb-1 mt-2 first:mt-0">{children}</h3>,
                                    blockquote: ({ children }) => <blockquote className="border-l-4 border-muted-foreground/30 pl-3 italic my-2">{children}</blockquote>,
                                  }}
                                >
                                  {(() => {
                                    const content = cleanMarkdownResponse(message.content);
                                    return content;
                                  })()}
                                </ReactMarkdown>
                              </div>
                            )}
                            
                            {/* Timestamp */}
                            <span className="text-xs opacity-70 mt-1 block">
                              {new Date(message.timestamp).toLocaleTimeString('es-ES', {
                                hour: '2-digit',
                                minute: '2-digit'
                              })}
                            </span>
                          </div>
                        </div>
                      );
                    })
                  )}

                  {/* Indicador de Typing */}
                  {isTyping && (
                    <div className="flex justify-start">
                      <div className="bg-muted rounded-lg px-4 py-2">
                        <AgentTypingIndicator agent={activeAgent} isTyping={true} />
                      </div>
                    </div>
                  )}

                  {/* Indicador de Error - DESHABILITADO: Los timeouts son lo suficientemente largos (10 min) */}
                  {/* {status === 'error' && (
                    <div className="flex items-center gap-2 p-3 bg-destructive/10 border border-destructive/20 rounded-lg">
                      <AlertTriangle className="w-4 h-4 text-destructive" />
                      <p className="text-xs text-destructive">
                        Error de conexión. Revisa tu conexión e intenta nuevamente.
                      </p>
                    </div>
                  )} */}

                  <div ref={messagesEndRef} />
                </div>
              </div>
            </div>

            {/* Input de Chat - Altura fija en el bottom */}
            <div className="p-4 border-t border-border bg-card shrink-0">
              <div className="space-y-3">
                {/* Archivos Adjuntos */}
                {attachedFiles.length > 0 && (
                  <AttachedFilesDropdown
                    files={attachedFiles}
                    onRemoveFile={onRemoveFile}
                    formatFileSize={formatFileSize}
                  />
                )}

                {/* Input */}
                <ChatInput
                  ref={textareaRef}
                  onSend={handleSend}
                  onAttach={handleAttach}
                  placeholder={
                    isDisabled 
                      ? "✅ Esta fase ya está completa. Avanza al siguiente agente." 
                      : "Escribe tu mensaje aquí..."
                  }
                  sendDisabled={status === 'error' || isTyping || isDisabled}
                  disabled={isDisabled}
                  showActions={!isDisabled}
                />
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
}