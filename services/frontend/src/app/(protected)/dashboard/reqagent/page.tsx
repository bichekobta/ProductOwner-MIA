'use client';

import { useState, useEffect, useCallback, useRef } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { useDropzone } from 'react-dropzone';
import { /* Brain, */ ArrowLeft, Lock, ArrowRight } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { AgentStatusIndicator } from '@/components/ui/agent-status-indicator';
import { Separator } from '@/components/ui/separator';
import { Tooltip, TooltipContent, TooltipTrigger, TooltipProvider } from '@/components/ui/tooltip';
import { useProjectStore } from '@/store/project-store';
import { useOrchestratorSSE } from '@/hooks/useOrchestratorSSE';
import { useTyping } from '@/hooks/useTyping';
import { AgentType, AttachedFile } from '@/types/agent-types';
import { getOrCreateSessionId } from '@/lib/session';
import { ensureProjectSession, getProjectSession, updateSessionStatus } from '@/lib/session-api';
import { processUploadedFiles, ProcessedFile } from '@/lib/file-processor';

// Componentes modulares
import WorkspaceArea from '@/components/dashboard/reqagent/WorkspaceArea';
import CollapsibleChat from '@/components/dashboard/reqagent/CollapsibleChat';
import ProjectBrainDrawer from '@/components/dashboard/reqagent/ProjectBrainDrawer';
import DiagramGenerationOverlay from '@/components/dashboard/reqagent/DiagramGenerationOverlay';
import { AgentTransitionModal } from '@/components/dashboard/reqagent/AgentTransitionModal';
import { EmailCaptureModal } from '@/components/dashboard/reqagent/EmailCaptureModal';
import { ErrorModal } from '@/components/ui/error-modal';

interface WorkspacePageProps {
  params: Promise<{ projectId: string }>;
}

function WorkspacePageContent({ params }: WorkspacePageProps) {
  const searchParams = useSearchParams();
  const projectId = searchParams.get('project') || '';
  const router = useRouter();

  // Estados principales
  const [activeAgent, setActiveAgent] = useState<AgentType>('pm');
  const [isBrainOpen, setIsBrainOpen] = useState(false);
  const [isChatCollapsed, setIsChatCollapsed] = useState(false);
  const [attachedFiles, setAttachedFiles] = useState<AttachedFile[]>([]);
  const [sessionId, setSessionId] = useState<string>('');
  // 🔥 Estados para rastrear qué fases están completas
  const [isOwnerComplete, setIsOwnerComplete] = useState<boolean>(false);
  const [isArchitectComplete, setIsArchitectComplete] = useState<boolean>(false);
  // 🔥 Estado para el modal de transición entre agentes
  const [transitionModal, setTransitionModal] = useState<{
    isOpen: boolean;
    fromAgent: AgentType;
    toAgent: AgentType;
    shouldTransition?: boolean; // 🔥 Nueva prop
    resources?: {
      confluence?: {
        title?: string;
        url?: string;
      };
      jira?: {
        backlogUrl?: string;
        epicCount?: number;
        storyCount?: number;
        taskCount?: number;
      };
    };
  } | null>(null);
  // 🔥 Estado para el modal de captura de email
  const [emailCaptureOpen, setEmailCaptureOpen] = useState<boolean>(false);
  const [userEmail, setUserEmail] = useState<string>('');
  const [emailPersisted, setEmailPersisted] = useState<boolean>(false);
  const [pendingTransition, setPendingTransition] = useState<{
    fromAgent: AgentType;
    toAgent: AgentType;
  } | null>(null);
  // ✅ Nueva bandera: prevenir que el modal aparezca múltiples veces
  const [emailModalShown, setEmailModalShown] = useState<boolean>(false);
  // ✅ Nueva bandera: prevenir que el modal de transición aparezca múltiples veces
  const [transitionModalShown, setTransitionModalShown] = useState<boolean>(false);
  
  // 🔥 Estado para el modal de error (quota exceeded, etc.)
  const [errorModal, setErrorModal] = useState<{
    isOpen: boolean;
    errorCode?: string;
    errorType?: string;
    message?: string;
    details?: any;
  }>({ isOpen: false });

  // Persist email if sessionId arrives after capture
  usePersistEmailOnSession(sessionId, userEmail, emailPersisted, setEmailPersisted);

  // ✅ Store con loadProjects
  const { currentProject, setCurrentProject, projects, loadProjects } = useProjectStore();

  // 🔥 Callback para manejar el switch de agente (con acceso al estado)
  const handleAgentSwitch = useCallback(async (agent: AgentType) => {
    console.log(`🔄 Auto-switching to ${agent} agent`);
    setActiveAgent(agent);
    
    // ✅ Resetear banderas de modales para futuras transiciones
    setEmailModalShown(false); // Permite mostrar el email modal en futuras transiciones
    setTransitionModalShown(false); // Permite mostrar el transition modal en futuras transiciones
    
    // 🔥 Marcar fases como completas según el agente al que se cambia
    let newPhase = '';
    if (agent === 'architect') {
      setIsOwnerComplete(true);
      newPhase = 'architect';
      console.log('✅ Owner phase completed - Architect tab enabled');
    } else if (agent === 'developer') {
      setIsOwnerComplete(true);
      setIsArchitectComplete(true);
      newPhase = 'developer';
      console.log('✅ Architect phase completed - Developer tab enabled');
    }

    // 💾 Persistir en backend
    if (sessionId && newPhase) {
      try {
        await updateSessionStatus(sessionId, { current_phase: newPhase });
        console.log(`💾 Phase persisted to backend: ${newPhase}`);
      } catch (err) {
        console.error('❌ Failed to persist phase to backend:', err);
      }
    }
  }, [sessionId]); // Dependencia sessionId

  // 🔥 Usar ref para actualizar la lógica sin causar re-renders del hook SSE
  const transitionRequestRef = useRef<((fromAgent: AgentType, toAgent: AgentType) => void) | null>(null);
  
  const handleAgentTransitionRequest = useCallback((fromAgent: AgentType, toAgent: AgentType) => {
    if (!transitionRequestRef.current) {
      return;
    }

    if (activeAgent !== fromAgent) {
      console.log(`⏸️ [Transition] Ignored: activeAgent=${activeAgent} fromAgent=${fromAgent}`);
      return;
    }

    if (activeAgent === 'developer') {
      console.log('⏸️ [Transition] Ignored: developer already active');
      return;
    }

    if (activeAgent === toAgent) {
      console.log(`⏸️ [Transition] Ignored: already on ${toAgent}`);
      return;
    }

    transitionRequestRef.current(fromAgent, toAgent);
  }, [activeAgent]);

  // Hook SSE Orchestrator
  const {
    messages,
    agentStatus,
    visualFeedback,
    backlog,
    showBacklog,
    ownerDiagram,
    architectDiagrams,
    developerWorkspace,
    sendMessage,
    connect,
    disconnect
  } = useOrchestratorSSE({
    params: {
      projectId,
      sessionId
    },
    onAgentSwitch: handleAgentSwitch,
    onAgentTransitionRequest: handleAgentTransitionRequest
  });

  // 🔥 Referencia para acceder siempre a messages actual (evitar stale closures)
  const messagesRef = useRef(messages);
  useEffect(() => {
    messagesRef.current = messages;
  }, [messages]);

  // 🔥 Detectar cambios en el último evento del developer y checar si hay error
  useEffect(() => {
    if (!messages || !messages.developer) return;
    
    const lastMessage = messages.developer[messages.developer.length - 1];
    if (!lastMessage) return;

    console.log('📨 [ErrorModal] Last developer message:', {
      content: lastMessage.content?.substring(0, 100) || 'N/A',
      data: lastMessage.data
    });

    // Si el contenido contiene "Tu plan de Codex"
    if (lastMessage.content && lastMessage.content.includes('Tu plan de Codex')) {
      console.log('🚨 [ErrorModal] QUOTA ERROR FOUND IN CONTENT!');
      if (!errorModal.isOpen) {
        setErrorModal({
          isOpen: true,
          errorCode: 'QUOTA_EXCEEDED',
          errorType: 'QUOTA_EXCEEDED',
          message: 'Tu plan de Codex ha alcanzado el límite de uso.',
          details: { service: 'codex' }
        });
      }
    }
  }, [messages?.developer?.length, errorModal.isOpen]);

  // 🔥 Detectar errores del agent en el estado del agente (fallback más directo)
  useEffect(() => {
    if (!agentStatus || !agentStatus.developer) {
      return;
    }

    const devStatus = agentStatus.developer;
    console.log('🔍 [ErrorModal] Checking agent status:', {
      status: devStatus.status,
      error: devStatus.error,
      currentEvent: devStatus.currentEvent
    });

    // Si hay un error en el estado del agente
    if (devStatus.error && !errorModal.isOpen) {
      console.log('🚨 [ErrorModal] Found error in agent status:', devStatus.error);
      
      // Detectar si es un error de cuota
      if (devStatus.error.includes('quota') || 
          devStatus.error.includes('Cuota') ||
          devStatus.error.includes('límite')) {
        console.log('💥 [ErrorModal] QUOTA ERROR DETECTED!');
        setErrorModal({
          isOpen: true,
          errorCode: 'QUOTA_EXCEEDED',
          errorType: 'QUOTA_EXCEEDED',
          message: 'Tu plan de Codex ha alcanzado el límite de uso.',
          details: { service: 'codex' }
        });
      }
    }
  }, [agentStatus, errorModal.isOpen]);

  // 🔥 Detectar errores en los mensajes del developer (especialmente quota exceeded)
  useEffect(() => {
    if (!messages || !messages.developer || messages.developer.length === 0) {
      return;
    }

    console.log('🔍 [ErrorModal] Checking developer messages, count:', messages.developer.length);

    // Buscar último mensaje con información de error
    const developerMessages = messages.developer;
    for (let i = developerMessages.length - 1; i >= 0; i--) {
      const message = developerMessages[i];
      
      console.log(`📨 [ErrorModal] Checking message ${i}:`, {
        hasContent: !!message.content,
        contentLength: message.content?.length || 0,
        hasData: !!message.data,
        data: message.data
      });
      
      // Buscar en contenido del mensaje
      if (message.content && typeof message.content === 'string') {
        // Detectar si contiene error de cuota
        if ((message.content.includes('QUOTA_EXCEEDED') || 
             message.content.includes('quota') || 
             message.content.includes('Tu plan de Codex')) &&
            !errorModal.isOpen) { // Solo mostrar si no está abierto
          
          console.log('🚨 [ErrorModal] Detected quota error in message:', message);
          setErrorModal({
            isOpen: true,
            errorCode: 'QUOTA_EXCEEDED',
            errorType: 'QUOTA_EXCEEDED',
            message: 'Tu plan de Codex ha alcanzado el límite de uso.',
            details: { service: 'codex' }
          });
          break;
        }
      }
      
      // Buscar en data si existe
      if (message.data && typeof message.data === 'object') {
        const data = message.data as any;
        console.log('🔎 [ErrorModal] Found data object:', data);
        if (data.error_type === 'QUOTA_EXCEEDED' && !errorModal.isOpen) {
          console.log('🚨 [ErrorModal] Detected quota error in data:', data);
          let details: any = { service: 'codex' };
          try {
            if (data.details && typeof data.details === 'string') {
              details = JSON.parse(data.details);
            }
          } catch (e) {
            console.warn('Could not parse details JSON:', e);
          }
          
          setErrorModal({
            isOpen: true,
            errorCode: data.error_code || 'QUOTA_EXCEEDED',
            errorType: data.error_type,
            message: data.error || 'Tu plan de Codex ha alcanzado el límite de uso.',
            details
          });
          break;
        }
      }
    }
  }, [messages, errorModal.isOpen]);


  // Dropzone para archivos
  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop: (acceptedFiles, rejectedFiles) => {
      // Validar máximo de archivos
      if (attachedFiles.length >= 3) {
        alert('❌ Ya has alcanzado el máximo de 3 archivos adjuntos. Elimina uno antes de agregar otro.');
        return;
      }
      
      // Mostrar errores de archivos rechazados
      if (rejectedFiles.length > 0) {
        const errors: string[] = [];
        rejectedFiles.forEach(({ file, errors: fileErrors }) => {
          fileErrors.forEach((error) => {
            if (error.code === 'file-too-large') {
              errors.push(`"${file.name}" excede el tamaño máximo de 100MB.`);
            } else if (error.code === 'file-invalid-type') {
              errors.push(`"${file.name}" no es un formato válido. Solo se permiten PDF, DOC, DOCX, TXT, MD e imágenes (PNG, JPG, GIF, WEBP, BMP, TIFF).`);
            } else {
              errors.push(`"${file.name}": ${error.message}`);
            }
          });
        });
        if (errors.length > 0) {
          alert('❌ Errores al adjuntar archivos:\n\n' + errors.join('\n'));
        }
      }
      
      // Validar cantidad total de archivos
      const totalFiles = attachedFiles.length + acceptedFiles.length;
      if (totalFiles > 3) {
        const remaining = 3 - attachedFiles.length;
        if (remaining > 0) {
          const filesToAdd = acceptedFiles.slice(0, remaining);
          const newFiles: AttachedFile[] = filesToAdd.map(file => ({
            id: crypto.randomUUID(),
            file,
            name: file.name,
            size: file.size,
            type: file.type
          }));
          setAttachedFiles(prev => [...prev, ...newFiles]);
          alert(`❌ Solo puedes adjuntar ${remaining} archivo(s) más. El máximo es 3 archivos.`);
        } else {
          alert('❌ Ya has alcanzado el máximo de 3 archivos adjuntos. Elimina uno antes de agregar otro.');
        }
        return;
      }
      
      // Agregar archivos aceptados
      if (acceptedFiles.length > 0) {
        const newFiles: AttachedFile[] = acceptedFiles.map(file => ({
          id: crypto.randomUUID(),
          file,
          name: file.name,
          size: file.size,
          type: file.type
        }));
        setAttachedFiles(prev => [...prev, ...newFiles]);
      }
    },
    noClick: true,
    noKeyboard: true,
    maxSize: 100 * 1024 * 1024, // 100MB
    accept: {
      'application/pdf': ['.pdf'],
      'application/msword': ['.doc'],
      'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx'],
      'text/plain': ['.txt'],
      'text/markdown': ['.md'],
      'image/png': ['.png'],
      'image/jpeg': ['.jpg', '.jpeg'],
      'image/gif': ['.gif'],
      'image/webp': ['.webp'],
      'image/bmp': ['.bmp'],
      'image/tiff': ['.tiff', '.tif']
    }
  });

  // ✅ CORREGIDO: Cargar proyectos desde backend y establecer el proyecto actual
  useEffect(() => {
    const loadCurrentProject = async () => {
      try {
        // Cargar todos los proyectos desde el backend si no están cargados
        if (projects.length === 0) {
          await loadProjects();
        }
      } catch (error) {
        console.error('Error loading projects:', error);
      }
    };

    loadCurrentProject();
  }, [projects.length, loadProjects]);

  // ✅ CORREGIDO: Establecer el proyecto actual cuando los proyectos se carguen
  useEffect(() => {
    if (projectId) {
      // Si ya hay proyectos cargados, buscar el proyecto
      if (projects.length > 0) {
        const project = projects.find(p => p.id === projectId);
        
        if (project) {
          // Proyecto encontrado en la lista
          console.log('✅ Proyecto encontrado:', project.name);
          setCurrentProject(project);
        } else {
          // Proyecto no encontrado, intentar cargar proyectos de nuevo
          console.warn(`⚠️ Proyecto ${projectId} no encontrado en la lista, recargando proyectos...`);
          loadProjects().then(() => {
            // Después de cargar, buscar de nuevo
            const { projects: reloadedProjects } = useProjectStore.getState();
            const foundProject = reloadedProjects.find(p => p.id === projectId);
            if (foundProject) {
              console.log('✅ Proyecto encontrado después de recargar:', foundProject.name);
              setCurrentProject(foundProject);
            } else {
              console.error(`❌ Proyecto ${projectId} no encontrado después de recargar`);
              setCurrentProject({
                id: projectId,
                name: 'Cargando proyecto...',
                description: 'Obteniendo información del proyecto',
                status: 'active',
                createdAt: new Date(),
                updatedAt: new Date()
              });
            }
          });
        }
      } else {
        // No hay proyectos cargados, cargar primero
        console.log('📥 Cargando proyectos para encontrar:', projectId);
        loadProjects();
      }
    }
  }, [projects, projectId, setCurrentProject, loadProjects]);

  // Inicializar sesión y conectar SSE
  useEffect(() => {
    const initSession = async () => {
      if (!projectId || !currentProject) {
        // Esperar a que el proyecto se cargue
        return;
      }

      try {
        // Asegurar que la sesión existe en el backend con el projectId correcto
        const sid = await ensureProjectSession({
          projectId: currentProject.id,
          projectName: currentProject.name,
          description: currentProject.description,
        });
        setSessionId(sid);
        console.log('✅ Sesión inicializada:', sid);

        // 🔥 FIX: Cargar estado de fases desde el backend
        try {
          const sessionData = await getProjectSession(sid);
          if (sessionData && sessionData.current_phase) {
            const phase = sessionData.current_phase;
            console.log('📊 Phase loaded from backend:', phase);

            if (phase === 'architect') {
              setIsOwnerComplete(true);
              setIsArchitectComplete(false);
            } else if (phase === 'developer') {
              setIsOwnerComplete(true);
              setIsArchitectComplete(true);
            } else {
              setIsOwnerComplete(false);
              setIsArchitectComplete(false);
            }
          }
        } catch (err) {
          console.error('Error fetching session details:', err);
        }
      } catch (error) {
        console.error('❌ Error al inicializar sesión:', error);
        // Fallback: usar sessionId de localStorage si existe
        const fallbackSid = getOrCreateSessionId(projectId);
        setSessionId(fallbackSid);
      }
    };
    initSession();
  }, [projectId, currentProject]);

  useEffect(() => {
    if (sessionId) {
      console.log('🔌 [Page] Connecting to orchestrator | sessionId=', sessionId);
      connect();
    }
    return () => {
      console.log('🔌 [Page] Disconnecting from orchestrator');
      disconnect();
    };
    // 🔥 FIX: Solo depender de sessionId, no de connect/disconnect
    // Esto evita reconexiones innecesarias cuando las funciones se recrean
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionId]);

  // 🔥 Extracción simple - si se ve en el chat, aquí también debe funcionar
  const extractResourcesFromLastMessage = useCallback((fromAgent: AgentType) => {
    console.log(`🔍 [Extract] Starting extraction for agent: ${fromAgent}`);
    
    const agentMessages = messages[fromAgent] || [];
    console.log(`🔍 [Extract] Agent ${fromAgent} has ${agentMessages.length} messages`);
    
    if (agentMessages.length === 0) {
      console.log(`❌ [Extract] No messages found for ${fromAgent}`);
      return undefined;
    }
    
    const content = agentMessages[agentMessages.length - 1]?.content || '';
    console.log(`🔍 [Extract] Content length: ${content.length}`);
    console.log(`🔍 [Extract] Content ends with:`, content.slice(-200));
    
    if (!content) {
      console.log(`❌ [Extract] Empty content for ${fromAgent}`);
      return undefined;
    }
    
    const resources: any = {};
    
    // Si en el chat se ven como links, entonces son markdown [texto](url)
    const confluenceMatch = content.match(/\[([^\]]*confluence[^\]]*)\]\(([^)]+)\)/i);
    const jiraMatch = content.match(/\[([^\]]*jira[^\]]*)\]\(([^)]+)\)/i);
    
    console.log(`🔍 [Extract] Confluence match:`, confluenceMatch ? 'FOUND' : 'NOT FOUND');
    console.log(`🔍 [Extract] Jira match:`, jiraMatch ? 'FOUND' : 'NOT FOUND');
    
    if (confluenceMatch) {
      resources.confluence = {
        url: confluenceMatch[2],
        title: 'Documento de requisitos'
      };
      console.log(`✅ [Extract] Confluence found:`, resources.confluence);
    }
    
    if (jiraMatch) {
      const epicsMatch = content.match(/(\d+)\s+épicas?/i);
      const storiesMatch = content.match(/(\d+)\s+historias?\s+de\s+usuario/i);
      const tasksMatch = content.match(/(\d+)\s+subtareas?\s+técnicas?/i);
      
      resources.jira = {
        backlogUrl: jiraMatch[2],
        epicCount: epicsMatch ? parseInt(epicsMatch[1]) : 0,
        storyCount: storiesMatch ? parseInt(storiesMatch[1]) : 0,
        taskCount: tasksMatch ? parseInt(tasksMatch[1]) : 0
      };
      console.log(`✅ [Extract] Jira found:`, resources.jira);
    }
    
    const hasResources = Object.keys(resources).length > 0;
    console.log(`🔍 [Extract] Final result:`, hasResources ? resources : 'NO RESOURCES');
    
    return hasResources ? resources : undefined;
  }, [messages]);

  // 🔥 Actualizar la lógica de transición con acceso a mensajes
  useEffect(() => {
    console.log(`🔧 [Transition] Setting up transition handler`);
    
    transitionRequestRef.current = (fromAgent: AgentType, toAgent: AgentType) => {
      console.log(`🚀 [Transition] TRIGGERED: ${fromAgent} -> ${toAgent}`);
      console.log(`🚀 [Transition] State: emailModalShown=${emailModalShown}, transitionModalShown=${transitionModalShown}`);

      // 🚫 CRITICAL FIX: Developer is the LAST agent - NO transition after Developer
      if (fromAgent === 'developer' || !toAgent) {
        console.log(`❌ [Transition] BLOCKED: Developer is final agent, no more transitions`);
        return;
      }

      // 🔥 Para architect → developer, primero mostrar modal de transición, luego email
      if (fromAgent === 'architect' && toAgent === 'developer') {
        if (!transitionModalShown) {
          console.log(`🎭 [Transition] Opening architect transition modal first`);
          
          // 🔥 Delay para asegurar que llegó el mensaje completo con recursos del architect
          setTimeout(() => {
            // Usar messagesRef para obtener el estado MÁS ACTUAL (evitar stale closure)
            const currentMessages = messagesRef.current;
            console.log(`🔍 [Transition-Delayed] Current messages for ${fromAgent}:`, currentMessages[fromAgent]?.length || 0);
            
            const agentMessages = currentMessages[fromAgent] || [];
            if (agentMessages.length === 0) {
              console.log(`❌ [Transition-Delayed] No messages for ${fromAgent}`);
              setTransitionModal({
                isOpen: true,
                fromAgent,
                toAgent,
                resources: undefined,
              });
              return;
            }
            
            const lastMessage = agentMessages[agentMessages.length - 1];
            const content = lastMessage?.content || '';
            console.log(`🔍 [Transition-Delayed] Last message length:`, content.length);
            console.log(`🔍 [Transition-Delayed] Last message ends with:`, content.slice(-200));
            
            // Extraer recursos directamente aquí en lugar de usar callback
            const resources: any = {};
            const confluenceMatch = content.match(/\[([^\]]*confluence[^\]]*)\]\(([^)]+)\)/i);
            
            console.log(`🔍 [Transition-Delayed] Confluence match:`, confluenceMatch ? 'FOUND' : 'NOT FOUND');
            
            if (confluenceMatch) {
              resources.confluence = {
                url: confluenceMatch[2],
                title: fromAgent === 'architect' ? 'Documentación de arquitectura' : 'Documento de requisitos'
              };
              console.log(`✅ [Transition-Delayed] Confluence found:`, resources.confluence);
            }
            
            const finalResources = Object.keys(resources).length > 0 ? resources : undefined;
            console.log(`🎭 [Transition-Delayed] Final architect resources:`, finalResources);
            
            setTransitionModal({
              isOpen: true,
              fromAgent,
              toAgent,
              resources: finalResources,
            });
          }, 500); // 0.5 segundos de delay
          
          setTransitionModalShown(true);
          console.log(`✅ [Transition] Architect modal will open after delay`);
          return;
        }
        return; // Si ya se mostró el modal de transición, no hacer nada más aquí
      }

      // Para otras transiciones (pm → architect), mostrar el modal normal
      if (!transitionModalShown) {
        console.log(`🎭 [Transition] Opening transition modal`);
        
        // 🔥 Delay para asegurar que llegó el mensaje completo con recursos
        setTimeout(() => {
          // Usar messagesRef para obtener el estado MÁS ACTUAL (evitar stale closure)
          const currentMessages = messagesRef.current;
          console.log(`🔍 [Transition-Delayed] Current messages for ${fromAgent}:`, currentMessages[fromAgent]?.length || 0);
          
          const agentMessages = currentMessages[fromAgent] || [];
          if (agentMessages.length === 0) {
            console.log(`❌ [Transition-Delayed] No messages for ${fromAgent}`);
            setTransitionModal({
              isOpen: true,
              fromAgent,
              toAgent,
              resources: undefined,
            });
            return;
          }
          
          const lastMessage = agentMessages[agentMessages.length - 1];
          const content = lastMessage?.content || '';
          console.log(`🔍 [Transition-Delayed] Last message length:`, content.length);
          console.log(`🔍 [Transition-Delayed] Last message ends with:`, content.slice(-200));
          
          // Extraer recursos directamente aquí en lugar de usar callback
          const resources: any = {};
          const confluenceMatch = content.match(/\[([^\]]*confluence[^\]]*)\]\(([^)]+)\)/i);
          const jiraMatch = content.match(/\[([^\]]*jira[^\]]*)\]\(([^)]+)\)/i);
          
          console.log(`🔍 [Transition-Delayed] Confluence match:`, confluenceMatch ? 'FOUND' : 'NOT FOUND');
          console.log(`🔍 [Transition-Delayed] Jira match:`, jiraMatch ? 'FOUND' : 'NOT FOUND');
          
          if (confluenceMatch) {
            resources.confluence = {
              url: confluenceMatch[2],
              title: fromAgent === 'architect' ? 'Documentación de arquitectura' : 'Documento de requisitos'
            };
            console.log(`✅ [Transition-Delayed] Confluence found:`, resources.confluence);
          }
          
          if (jiraMatch) {
            const epicsMatch = content.match(/(\d+)\s+épicas?/i);
            const storiesMatch = content.match(/(\d+)\s+historias?\s+de\s+usuario/i);
            const tasksMatch = content.match(/(\d+)\s+subtareas?\s+técnicas?/i);
            
            resources.jira = {
              backlogUrl: jiraMatch[2],
              epicCount: epicsMatch ? parseInt(epicsMatch[1]) : 0,
              storyCount: storiesMatch ? parseInt(storiesMatch[1]) : 0,
              taskCount: tasksMatch ? parseInt(tasksMatch[1]) : 0
            };
            console.log(`✅ [Transition-Delayed] Jira found:`, resources.jira);
          }
          
          const finalResources = Object.keys(resources).length > 0 ? resources : undefined;
          console.log(`🎭 [Transition-Delayed] Final resources:`, finalResources);
          
          setTransitionModal({
            isOpen: true,
            fromAgent,
            toAgent,
            resources: finalResources,
          });
        }, 500); // 0.5 segundos de delay
        
        setTransitionModalShown(true);
        console.log(`✅ [Transition] Modal will open after delay`);
      } else {
        console.log(`⏸️ [Transition] Modal already shown, skipping`);
      }
    };
  }, [messages, emailModalShown, transitionModalShown]);

  // Handlers
  const handleSendMessage = async (content: string, files?: File[]) => {
    if (!content.trim() && (!files || files.length === 0)) return;

    let processedFiles: ProcessedFile[] = [];
    if (files && files.length > 0) {
      processedFiles = await processUploadedFiles(files);
    }

    sendMessage(activeAgent, content, files || []);
    setAttachedFiles([]);
  };

  const handleRemoveFile = (fileId: string) => {
    setAttachedFiles(prev => prev.filter(f => f.id !== fileId));
  };

  // Obtener datos del agente activo
  const activeAgentMessages = messages[activeAgent] || [];
  const activeAgentStatus = agentStatus[activeAgent];
  // 🔥 Usar store global NO reactivo para typing - NO depende de re-renders
  const isAgentTyping = useTyping(activeAgent);
  const activeVisualFeedback = visualFeedback[activeAgent];
  
  // 🔥 Detectar si se están generando diagramas (overlay a nivel de página)
  const isGeneratingDiagrams = agentStatus.architect?.isSpinnerDiagrams === true;
  
  // 🔥 DEBUG: Log para verificar el estado de los diagramas
  useEffect(() => {
    console.log('🔍 [page.tsx] Diagram generation status:', {
      isGeneratingDiagrams,
      architectStatus: agentStatus.architect,
      isSpinnerDiagrams: agentStatus.architect?.isSpinnerDiagrams,
      agentStatus: JSON.stringify(agentStatus, null, 2)
    });
    if (isGeneratingDiagrams) {
      console.log(`🎯 [page.tsx] Pasando isGeneratingDiagrams=true al overlay`);
    }
  }, [isGeneratingDiagrams, agentStatus]);

  return (
    <div className="flex flex-col h-[calc(100vh-4rem)]">
      {/* ✅ Header con Datos Reales del Proyecto + Botones de Agentes */}
      <div className="flex items-center justify-between px-4 py-2 border-b bg-card shrink-0">
        {/* Left: Back button + Project info */}
        <div className="flex items-center gap-3 min-w-0 flex-1">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => router.push('/dashboard/proyectos')}
            className="shrink-0"
          >
            <ArrowLeft className="w-4 h-4 mr-2" />
            Proyectos
          </Button>
          <Separator orientation="vertical" className="h-6 shrink-0" />
          <div className="min-w-0 flex-1">
            {/* ✅ CORREGIDO: Mostrar nombre real del proyecto */}
            <h1 className="text-base font-semibold truncate">
              {currentProject?.name || 'Cargando...'}
            </h1>
            <p className="text-xs text-muted-foreground truncate">
              {currentProject?.description || 'Espacio de Trabajo Colaborativo'}
            </p>
          </div>
        </div>

        {/* Center: Agent Tabs */}
        <div className="flex items-center gap-2 shrink-0">
          {/* Solo pestaña PO */}
          <div className="flex items-center gap-2">
            <AgentStatusIndicator agent="pm" status={agentStatus.pm.status} size="sm" />
            <span className="ml-1.5 font-medium text-xs text-yellow-600">PO</span>
          </div>
        </div>

        {/* Right: Brain button */}
        {/* <div className="flex items-center justify-end gap-2 shrink-0 flex-1">
          <Button
            onClick={() => setIsBrainOpen(true)}
            variant="default"
            size="sm"
            className="bg-purple-600 hover:bg-purple-700 text-white"
          >
            <Brain className="w-4 h-4 mr-2" />
            Cerebro
          </Button>
        </div> */}
      </div>

      {/* ✅ Workspace + Chat - Sin padding extra */}
      {/* 🔥 Developer: Ocultar chat y mostrar workspace completo */}
      <div className="flex-1 flex overflow-hidden">
        <div className="overflow-auto w-full">
          <WorkspaceArea
            activeAgent="pm"
            visualFeedback={activeVisualFeedback}
            backlog={backlog}
            showBacklog={showBacklog}
            ownerDiagram={ownerDiagram}
            architectDiagrams={architectDiagrams}
            agentStatus={agentStatus.pm}
            developerWorkspace={developerWorkspace}
            projectId={projectId || currentProject?.id || null}
          />
        </div>
        {/* Solo chat PO */}
        <CollapsibleChat
          activeAgent="pm"
          messages={messages.pm || []}
          attachedFiles={attachedFiles}
          isTyping={isAgentTyping}
          isChatCollapsed={isChatCollapsed}
          status={agentStatus.pm.status}
          isDisabled={isOwnerComplete}
          onToggleCollapse={() => setIsChatCollapsed(!isChatCollapsed)}
          onSendMessage={handleSendMessage}
          onRemoveFile={handleRemoveFile}
          onFilesDrop={(files) => {
            // Validar máximo de archivos
            if (attachedFiles.length >= 3) {
              alert('❌ Ya has alcanzado el máximo de 3 archivos adjuntos. Elimina uno antes de agregar otro.');
              return;
            }
            // Validar formato y tamaño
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
              if (remaining > 0) {
                const filesToAdd = validFiles.slice(0, remaining);
                const newFiles: AttachedFile[] = filesToAdd.map(file => ({
                  id: crypto.randomUUID(),
                  file,
                  name: file.name,
                  size: file.size,
                  type: file.type
                }));
                setAttachedFiles(prev => [...prev, ...newFiles]);
                alert(`❌ Solo puedes adjuntar ${remaining} archivo(s) más. El máximo es 3 archivos.`);
              } else {
                alert('❌ Ya has alcanzado el máximo de 3 archivos adjuntos. Elimina uno antes de agregar otro.');
              }
              return;
            }
            // Mostrar errores si los hay
            if (errors.length > 0) {
              alert('❌ Errores al adjuntar archivos:\n\n' + errors.join('\n'));
              return;
            }
            // Agregar archivos válidos
            if (validFiles.length > 0) {
              const newFiles: AttachedFile[] = validFiles.map(file => ({
                id: crypto.randomUUID(),
                file,
                name: file.name,
                size: file.size,
                type: file.type
              }));
              setAttachedFiles(prev => [...prev, ...newFiles]);
            }
          }}
          getRootProps={getRootProps}
          getInputProps={getInputProps}
          isDragActive={isDragActive}
        />
      </div>

      {/* Project Brain Drawer */}
      <ProjectBrainDrawer
        isOpen={isBrainOpen}
        onClose={() => setIsBrainOpen(false)}
        projectId={projectId}
        projectName={currentProject?.name || 'Proyecto'}
      />
      
      {/* 🔥 Overlay de generación de diagramas - bloquea toda la página */}
      <DiagramGenerationOverlay isVisible={isGeneratingDiagrams} />
      
      {/* 🔥 Modal de captura de email antes de pasar a developer */}
      {emailCaptureOpen && pendingTransition && (
        <EmailCaptureModal
          isOpen={emailCaptureOpen}
          onEmailSubmit={async (email) => {
            // Guardar el email
            setUserEmail(email);
            setEmailCaptureOpen(false); // ✅ Cerrar inmediatamente

            // Persistir en la sesión para que lo use el developer
            if (sessionId) {
              try {
                await updateSessionStatus(sessionId, { context: { notification_email: email } });
                console.log('📧 Notification email persisted to session context');
                setEmailPersisted(true);
              } catch (err) {
                console.error('❌ Failed to persist notification email to session context', err);
              }
            }
            
            // 🔥 Mostrar modal de transición normal (igual que PMO)
            console.log(`🚀 [Email] Showing transition modal: ${pendingTransition.fromAgent} → ${pendingTransition.toAgent}`);
            setTransitionModal({
              isOpen: true,
              fromAgent: pendingTransition.fromAgent,
              toAgent: pendingTransition.toAgent,
              resources: undefined, // Sin recursos, solo transición
            });
            
            // Limpiar transición pendiente
            setPendingTransition(null);
          }}
          onClose={() => {
            setEmailCaptureOpen(false); // ✅ Cerrar modal
            setPendingTransition(null); // ✅ Limpiar transición
            // NO resetear emailModalShown - el modal ya fue mostrado
          }}
        />
      )}
      
      {/* 🔥 Modal de transición entre agentes */}
      {transitionModal && (
        <AgentTransitionModal
          isOpen={transitionModal.isOpen}
          fromAgent={transitionModal.fromAgent}
          toAgent={transitionModal.toAgent}
          resources={transitionModal.resources}
          shouldTransition={transitionModal.shouldTransition}
          onTransitionComplete={() => {
            // Cerrar el modal
            setTransitionModal(null);
            // Marcar la fase del PO como completa para deshabilitar el input
            setIsOwnerComplete(true);
            // 🔥 El modal se encarga de hacer el switch durante la animación
          }}
          onAgentSwitch={handleAgentSwitch} // 🔥 Nueva prop para hacer switch durante animación
          onEmailModalRequest={() => {
            // 🔥 Abrir modal de email después de la transición architect → developer
            console.log('🎭 [Page] Opening email modal after architect transition');
            setPendingTransition({ 
              fromAgent: transitionModal.fromAgent, 
              toAgent: transitionModal.toAgent 
            });
            setEmailCaptureOpen(true);
            setEmailModalShown(true);
          }}
        />
      )}

      {/* 🔥 Modal de error (quota exceeded, etc.) */}
      {errorModal.isOpen && (
        <ErrorModal
          open={errorModal.isOpen}
          onClose={() => setErrorModal({ isOpen: false })}
          errorCode={errorModal.errorCode}
          errorType={errorModal.errorType}
          message={errorModal.message || 'Ha ocurrido un error'}
          details={errorModal.details}
        />
      )}
    </div>
  );
}

export default function WorkspacePage(props: WorkspacePageProps) {
  return <WorkspacePageContent {...props} />;
}

// Persist pending email when a sessionId becomes available (e.g., async creation)
// This avoids losing the email if the modal was captured before sessionId was set.
function usePersistEmailOnSession(
  sessionId: string,
  email: string,
  alreadyPersisted: boolean,
  markPersisted: (value: boolean) => void
) {
  useEffect(() => {
    const persist = async () => {
      if (!sessionId || !email || alreadyPersisted) return;
      try {
        await updateSessionStatus(sessionId, { context: { notification_email: email } });
        console.log('📧 Notification email persisted (deferred) | session=', sessionId);
        markPersisted(true);
      } catch (err) {
        console.error('❌ Deferred email persist failed', err);
      }
    };
    void persist();
  }, [sessionId, email, alreadyPersisted, markPersisted]);
}
