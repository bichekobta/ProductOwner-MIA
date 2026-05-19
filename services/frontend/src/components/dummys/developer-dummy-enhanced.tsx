import { Card } from "../ui/card";
import { Badge } from "../ui/badge";
import { Separator } from "../ui/separator";
import { FileText, Folder, FolderOpen, GitBranch, Code, Database, TestTube, FileSearch, GitCommit, CheckCircle, Clock, Brain, Zap } from "lucide-react";
import { cn } from "@/lib/utils";
import { useState, useEffect, useCallback, useRef } from "react";
import { motion, AnimatePresence } from "framer-motion";

// Variantes de animación para el efecto push vertical
const pushVariants = {
  enter: {
    y: "100%",
    opacity: 0,
    scale: 0.95,
  },
  center: {
    y: 0,
    opacity: 1,
    scale: 1,
  },
  exit: {
    y: "-100%",
    opacity: 0,
    scale: 0.95,
  },
};

// Hook personalizado para animación de líneas completas
const useLineByLineAnimation = (lines: string[], delay: number = 500) => {
  const [visibleLines, setVisibleLines] = useState<string[]>([]);
  const [currentLineIndex, setCurrentLineIndex] = useState(0);
  const [isComplete, setIsComplete] = useState(false);
  const timeoutRef = useRef<NodeJS.Timeout | null>(null);

  useEffect(() => {
    if (currentLineIndex < lines.length) {
      timeoutRef.current = setTimeout(() => {
        setVisibleLines(prev => [...prev, lines[currentLineIndex]]);
        setCurrentLineIndex(prev => prev + 1);
      }, currentLineIndex === 0 ? delay : delay);
    } else if (currentLineIndex === lines.length && !isComplete) {
      setIsComplete(true);
    }

    return () => {
      if (timeoutRef.current) {
        clearTimeout(timeoutRef.current);
      }
    };
  }, [currentLineIndex, lines, delay, isComplete]);

  const reset = useCallback(() => {
    setVisibleLines([]);
    setCurrentLineIndex(0);
    setIsComplete(false);
  }, []);

  return { visibleLines, isComplete, reset, currentLineIndex };
};

interface FileItem {
  name: string;
  type: "file" | "folder";
  isOpen?: boolean;
  linesAdded?: number;
  isSelected?: boolean;
  isNew?: boolean;
}

interface FolderStructure {
  name: string;
  type: "folder";
  isOpen: boolean;
  children: (FileItem | FolderStructure)[];
}

interface CodeTemplate {
  id: string;
  filename: string;
  color: "purple" | "blue" | "green" | "orange" | "red";
  lines: string[];
  syntax: Record<number, string>;
  workState: DeveloperWorkState;
  duration: number;
}

type DeveloperWorkState = 
  | "thinking"
  | "analyzing-requirements"
  | "creating-repository" 
  | "setting-up-structure"
  | "installing-dependencies"
  | "implementing-components"
  | "configuring-services"
  | "writing-tests"
  | "documenting-code"
  | "pushing-to-bitbucket";

// Templates de código realistas para el developer agent
const codeTemplates: CodeTemplate[] = [
  {
    id: "package-json",
    filename: "package.json",
    color: "purple",
    workState: "installing-dependencies",
    duration: 8000,
    lines: [
      "{",
      "  \"name\": \"ai-factory-frontend\",",
      "  \"version\": \"1.0.0\",",
      "  \"private\": true,",
      "  \"scripts\": {",
      "    \"dev\": \"next dev --turbo\",",
      "    \"build\": \"next build\",",
      "    \"start\": \"next start\",",
      "    \"lint\": \"next lint\"",
      "  },",
      "  \"dependencies\": {",
      "    \"next\": \"^15.5.3\",",
      "    \"react\": \"^19.0.0\",",
      "    \"typescript\": \"^5.0.0\",",
      "    \"tailwindcss\": \"^4.0.0\"",
      "  }",
      "}"
    ],
    syntax: {
      0: "text-chart-2",
      1: "text-primary",
      2: "text-primary", 
      3: "text-primary",
      4: "text-chart-3",
      5: "text-muted-foreground ml-4",
      6: "text-muted-foreground ml-4",
      7: "text-muted-foreground ml-4",
      8: "text-muted-foreground ml-4",
      9: "text-chart-3",
      10: "text-muted-foreground ml-4",
      11: "text-muted-foreground ml-4",
      12: "text-muted-foreground ml-4",
      13: "text-muted-foreground ml-4",
      14: "text-chart-2"
    }
  },
  {
    id: "dockerfile",
    filename: "Dockerfile",
    color: "blue", 
    workState: "setting-up-structure",
    duration: 8000,
    lines: [
      "FROM node:18-alpine",
      "",
      "WORKDIR /app",
      "",
      "COPY package*.json ./",
      "RUN npm ci --only=production",
      "",
      "COPY . .",
      "RUN npm run build",
      "",
      "EXPOSE 3000",
      "CMD [\"npm\", \"start\"]"
    ],
    syntax: {
      0: "text-chart-3",
      2: "text-chart-3",
      4: "text-chart-3",
      5: "text-chart-3",
      7: "text-chart-3",
      8: "text-chart-3",
      10: "text-chart-3",
      11: "text-chart-2"
    }
  },
  {
    id: "api-route",
    filename: "app/api/agents/chat/route.ts",
    color: "green",
    workState: "implementing-components",
    duration: 8000,
    lines: [
      "import { NextRequest } from 'next/server'",
      "import { StreamingTextResponse } from 'ai'",
      "",
      "export async function POST(req: NextRequest) {",
      "  try {",
      "    const { messages, agent } = await req.json()",
      "",
      "    const response = await fetch(",
      "      `${process.env.AGENT_API_URL}/chat`,",
      "      {",
      "        method: 'POST',",
      "        headers: { 'Content-Type': 'application/json' },",
      "        body: JSON.stringify({ messages, agent })",
      "      }",
      "    )",
      "",
      "    return new StreamingTextResponse(response.body)",
      "  } catch (error) {",
      "    return new Response('Error', { status: 500 })",
      "  }",
      "}"
    ],
    syntax: {
      0: "text-chart-3",
      1: "text-chart-3",
      3: "text-primary",
      4: "text-chart-2 ml-4",
      5: "text-muted-foreground ml-8",
      7: "text-muted-foreground ml-8",
      8: "text-muted-foreground ml-8",
      9: "text-muted-foreground ml-8",
      10: "text-muted-foreground ml-8",
      11: "text-muted-foreground ml-8",
      12: "text-muted-foreground ml-8",
      13: "text-muted-foreground ml-4",
      14: "text-chart-2 ml-4",
      15: "text-muted-foreground ml-8",
      16: "text-muted-foreground ml-4",
      17: "text-muted-foreground"
    }
  },
  {
    id: "component",
    filename: "components/ui/button.tsx",
    color: "orange",
    workState: "implementing-components", 
    duration: 8000,
    lines: [
      "import * as React from 'react'",
      "import { Slot } from '@radix-ui/react-slot'",
      "import { cva, type VariantProps } from 'class-variance-authority'",
      "",
      "const buttonVariants = cva(",
      "  'inline-flex items-center justify-center rounded-md text-sm font-medium'",
      ")",
      "",
      "export interface ButtonProps",
      "  extends React.ButtonHTMLAttributes<HTMLButtonElement>,",
      "    VariantProps<typeof buttonVariants> {",
      "  asChild?: boolean",
      "}",
      "",
      "const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(",
      "  ({ className, variant, size, asChild = false, ...props }, ref) => {",
      "    const Comp = asChild ? Slot : 'button'",
      "    return (",
      "      <Comp",
      "        className={cn(buttonVariants({ variant, size, className }))}",
      "        ref={ref}",
      "        {...props}",
      "      />",
      "    )",
      "  }",
      ")",
      "Button.displayName = 'Button'",
      "",
      "export { Button, buttonVariants }"
    ],
    syntax: {
      0: "text-chart-3",
      1: "text-chart-3",
      2: "text-chart-3",
      4: "text-chart-2",
      5: "text-muted-foreground ml-4",
      6: "text-muted-foreground ml-4",
      7: "text-primary",
      8: "text-muted-foreground ml-4",
      9: "text-muted-foreground ml-4",
      10: "text-muted-foreground ml-4",
      11: "text-muted-foreground ml-4",
      12: "text-chart-2",
      13: "text-muted-foreground ml-4",
      14: "text-muted-foreground ml-8",
      15: "text-muted-foreground ml-8",
      16: "text-muted-foreground ml-8",
      17: "text-muted-foreground ml-8",
      18: "text-muted-foreground ml-8",
      19: "text-muted-foreground ml-8",
      20: "text-muted-foreground ml-4",
      21: "text-muted-foreground",
      22: "text-muted-foreground",
      23: "text-muted-foreground"
    }
  },
  {
    id: "test-file",
    filename: "tests/button.test.tsx",
    color: "red",
    workState: "writing-tests",
    duration: 8000,
    lines: [
      "import { render, screen } from '@testing-library/react'",
      "import { Button } from '@/components/ui/button'",
      "",
      "describe('Button Component', () => {",
      "  it('renders button with text', () => {",
      "    render(<Button>Click me</Button>)",
      "    expect(screen.getByRole('button')).toBeInTheDocument()",
      "  })",
      "",
      "  it('handles click events', () => {",
      "    const handleClick = jest.fn()",
      "    render(<Button onClick={handleClick}>Click me</Button>)",
      "    ",
      "    screen.getByRole('button').click()",
      "    expect(handleClick).toHaveBeenCalledTimes(1)",
      "  })",
      "})"
    ],
    syntax: {
      0: "text-chart-3",
      1: "text-chart-3",
      3: "text-primary",
      4: "text-muted-foreground ml-4",
      5: "text-muted-foreground ml-8",
      6: "text-muted-foreground ml-8",
      7: "text-muted-foreground ml-4",
      8: "text-muted-foreground ml-4",
      9: "text-muted-foreground ml-8",
      10: "text-muted-foreground ml-8",
      11: "text-muted-foreground ml-8",
      12: "text-muted-foreground ml-8",
      13: "text-muted-foreground ml-4",
      14: "text-muted-foreground"
    }
  },
  {
    id: "readme-md",
    filename: "README.md",
    color: "orange",
    workState: "documenting-code",
    duration: 10000,
    lines: [
      "# AI Factory Frontend",
      "",
      "Aplicación frontend para el sistema AI Factory desarrollada con Next.js 15.",
      "",
      "## 🚀 Características",
      "",
      "- **Framework**: Next.js 15.5.3 con App Router",
      "- **Lenguaje**: TypeScript con modo estricto",
      "- **Estilos**: TailwindCSS v4 con variables CSS",
      "- **Componentes**: Shadcn/ui con Radix UI",
      "- **Estado**: Zustand v5",
      "",
      "## 📦 Instalación",
      "",
      "```bash",
      "npm install",
      "npm run dev",
      "```",
      "",
      "## 🏗️ Estructura del Proyecto",
      "",
      "```",
      "src/",
      "├── app/                    # Páginas y layouts",
      "├── components/             # Componentes reutilizables",
      "├── hooks/                  # Custom hooks",
      "├── lib/                    # Utilidades",
      "└── store/                  # Estado global",
      "```",
      "",
      "## 🛠️ Scripts Disponibles",
      "",
      "- `npm run dev` - Servidor de desarrollo",
      "- `npm run build` - Build de producción",
      "- `npm run start` - Servidor de producción",
      "- `npm run lint` - Linter ESLint"
    ],
    syntax: {
      0: "text-primary font-bold",
      2: "text-foreground",
      4: "text-chart-3 font-bold",
      6: "text-chart-2",
      7: "text-chart-2",
      8: "text-chart-2",
      9: "text-chart-2",
      10: "text-chart-2",
      11: "text-chart-2",
      12: "text-chart-2",
      13: "text-chart-2",
      14: "text-chart-2",
      15: "text-chart-3 font-bold",
      17: "text-muted-foreground",
      18: "text-muted-foreground",
      19: "text-muted-foreground",
      20: "text-muted-foreground",
      21: "text-chart-3 font-bold",
      23: "text-muted-foreground",
      24: "text-muted-foreground",
      25: "text-muted-foreground",
      26: "text-muted-foreground",
      27: "text-muted-foreground",
      28: "text-muted-foreground",
      29: "text-chart-3 font-bold",
      31: "text-chart-2",
      32: "text-chart-2",
      33: "text-chart-2",
      34: "text-chart-2"
    }
  },
  {
    id: "git-commands",
    filename: "git-commands.sh",
    color: "green",
    workState: "pushing-to-bitbucket",
    duration: 6000,
    lines: [
      "# Subiendo cambios a Bitbucket",
      "",
      "git add .",
      "git status",
      "",
      "git commit -m \"feat: implementar componentes base del frontend\"",
      "",
      "git push origin main",
      "",
      "# Verificando estado del repositorio",
      "git log --oneline -5",
      "",
      "# Sincronizando con Bitbucket",
      "git remote -v",
      "",
      "echo \"✅ Cambios subidos exitosamente a Bitbucket\""
    ],
    syntax: {
      0: "text-chart-3",
      2: "text-chart-2",
      3: "text-chart-2",
      5: "text-chart-2",
      7: "text-chart-2",
      9: "text-chart-3",
      10: "text-chart-2",
      12: "text-chart-3",
      13: "text-chart-2",
      15: "text-chart-3",
      16: "text-chart-2"
    }
  }
];

// Estados de trabajo con títulos descriptivos
const workStateTitles: Record<DeveloperWorkState, string> = {
  "thinking": "Recibiendo instrucciones del arquitecto...",
  "analyzing-requirements": "Analizando especificaciones técnicas",
  "creating-repository": "Creando repositorio en Bitbucket", 
  "setting-up-structure": "Configurando estructura del proyecto",
  "installing-dependencies": "Instalando dependencias",
  "implementing-components": "Implementando componentes base",
  "configuring-services": "Configurando servicios y APIs",
  "writing-tests": "Escribiendo tests unitarios",
  "documenting-code": "Documentando código",
  "pushing-to-bitbucket": "Subiendo cambios a Bitbucket"
};

// Estructura de archivos base persistente
const getBaseFileStructure = (): (FileItem | FolderStructure)[] => [
  {
    name: "app",
    type: "folder",
    isOpen: true,
    children: [
      { name: "globals.css", type: "file", linesAdded: 125 },
      { name: "page.tsx", type: "file", linesAdded: 10 }
    ],
  },
  {
    name: "components",
    type: "folder", 
    isOpen: true,
    children: [
      {
        name: "ui",
        type: "folder",
        isOpen: true,
        children: [
          { name: "badge.tsx", type: "file", linesAdded: 30 },
          { name: "separator.tsx", type: "file", linesAdded: 23 },
          { name: "canvas-board.tsx", type: "file", linesAdded: 192 },
          { name: "canvas-connections.tsx", type: "file", linesAdded: 74 },
          { name: "canvas-node.tsx", type: "file", linesAdded: 145 },
          { name: "canvas-toolbar.tsx", type: "file", linesAdded: 68 }
        ],
      },
    ],
  }
];

// Archivos que se agregan en cada estado
const getFilesForState = (state: DeveloperWorkState): { path: string[], file: FileItem | FolderStructure }[] => {
  switch (state) {
    case "setting-up-structure":
      return [
        { path: [], file: { name: "package.json", type: "file", linesAdded: 75, isNew: true } },
        { path: [], file: { name: "Dockerfile", type: "file", linesAdded: 45, isNew: true } },
        { path: [], file: { name: "next.config.ts", type: "file", linesAdded: 25, isNew: true } }
      ];
    
    case "implementing-components":
      return [
        { 
          path: ["app", "api", "agents", "chat"], 
          file: { name: "route.ts", type: "file", linesAdded: 45, isNew: true }
        },
        { 
          path: ["components", "ui"], 
          file: { name: "button.tsx", type: "file", linesAdded: 85, isNew: true }
        },
        { 
          path: ["components", "ui"], 
          file: { name: "input.tsx", type: "file", linesAdded: 65, isNew: true }
        }
      ];
    
    case "configuring-services":
      return [
        { 
          path: ["lib"], 
          file: { name: "api.ts", type: "file", linesAdded: 120, isNew: true }
        },
        { 
          path: ["lib"], 
          file: { name: "utils.ts", type: "file", linesAdded: 35, isNew: true }
        }
      ];
    
    case "writing-tests":
      return [
        { 
          path: ["tests"], 
          file: { name: "button.test.tsx", type: "file", linesAdded: 42, isNew: true }
        },
        { 
          path: ["tests"], 
          file: { name: "api.test.ts", type: "file", linesAdded: 38, isNew: true }
        }
      ];
    
    case "documenting-code":
      return [
        { path: [], file: { name: "README.md", type: "file", linesAdded: 95, isNew: true } },
        { path: [], file: { name: "CHANGELOG.md", type: "file", linesAdded: 28, isNew: true } }
      ];
    
    case "pushing-to-bitbucket":
      return [
        { path: [], file: { name: ".gitignore", type: "file", linesAdded: 15, isNew: true } }
      ];
    
    default:
      return [];
  }
};

// Función para agregar archivos a la estructura existente
const addFilesToStructure = (
  structure: (FileItem | FolderStructure)[], 
  filesToAdd: { path: string[], file: FileItem | FolderStructure }[]
): (FileItem | FolderStructure)[] => {
  const newStructure = JSON.parse(JSON.stringify(structure)); // Deep clone
  
  filesToAdd.forEach(({ path, file }) => {
    let currentLevel = newStructure;
    
    // Navegar o crear la estructura de carpetas
    for (let i = 0; i < path.length; i++) {
      const folderName = path[i];
      let existingFolder = currentLevel.find((item: FileItem | FolderStructure) => item.name === folderName && item.type === "folder") as FolderStructure;
      
      if (!existingFolder) {
        // Crear nueva carpeta
        const newFolder: FolderStructure = {
          name: folderName,
          type: "folder",
          isOpen: true,
          children: []
        };
        currentLevel.push(newFolder);
        existingFolder = newFolder;
      }
      
      currentLevel = existingFolder.children;
    }
    
    // Agregar el archivo
    const existingFile = currentLevel.find((item: FileItem | FolderStructure) => item.name === file.name);
    if (!existingFile) {
      currentLevel.push(file);
    }
  });
  
  return newStructure;
};

const FileExplorerItem = ({
  item,
  level = 0,
}: {
  item: FileItem | FolderStructure;
  level?: number;
}) => {
  const isFolder = item.type === "folder";
  const folderItem = item as FolderStructure;
  const fileItem = item as FileItem;

  return (
    <div className="select-none">
      <div
        className={cn(
          "flex items-center gap-2 py-1 px-2 rounded-sm cursor-pointer hover:bg-accent/50 transition-all duration-300",
          fileItem.isSelected && "bg-accent",
          fileItem.isNew && "bg-chart-2/10 border border-chart-2/30 animate-pulse",
          level > 0 && "ml-4"
        )}
        style={{ paddingLeft: `${level * 16 + 8}px` }}
      >
        {isFolder ? (
          folderItem.isOpen ? (
            <FolderOpen className="h-4 w-4 text-primary" />
          ) : (
            <Folder className="h-4 w-4 text-primary" />
          )
        ) : (
          <FileText className={cn(
            "h-4 w-4",
            fileItem.isNew ? "text-chart-2" : "text-muted-foreground"
          )} />
        )}
        <span className={cn(
          "text-sm flex-1 transition-colors duration-300",
          fileItem.isNew ? "text-chart-2 font-medium" : "text-foreground"
        )}>
          {item.name}
        </span>
        {!isFolder && fileItem.linesAdded && (
          <Badge
            variant="secondary"
            className={cn(
              "text-xs px-1.5 py-0.5 transition-all duration-300",
              fileItem.isNew 
                ? "bg-chart-2/20 text-chart-2 border-chart-2/30 animate-pulse" 
                : "bg-chart-2/20 text-chart-2 border-chart-2/30"
            )}
          >
            +{fileItem.linesAdded}
          </Badge>
        )}
      </div>
      {isFolder &&
        folderItem.isOpen &&
        folderItem.children.map((child, index) => (
          <FileExplorerItem key={index} item={child} level={level + 1} />
        ))}
    </div>
  );
};

interface CodeWindowProps {
  filename: string;
  color: "purple" | "blue" | "green" | "orange" | "red";
  children: React.ReactNode;
  isActive?: boolean;
}

const CodeWindow = ({ filename, color, children, isActive = false }: CodeWindowProps) => {
  const colorClasses = {
    purple: {
      glow: "bg-purple-500/10",
      border: "border-purple-500/50",
      title: "via-purple-500",
    },
    blue: {
      glow: "bg-blue-500/10", 
      border: "border-blue-500/50",
      title: "via-blue-500",
    },
    green: {
      glow: "bg-green-500/10",
      border: "border-green-500/50", 
      title: "via-green-500",
    },
    orange: {
      glow: "bg-orange-500/10",
      border: "border-orange-500/50",
      title: "via-orange-500",
    },
    red: {
      glow: "bg-red-500/10",
      border: "border-red-500/50",
      title: "via-red-500",
    },
  };

  const currentColor = colorClasses[color];

  return (
    <div className={cn(
      "relative max-w-xl mx-auto w-full transition-all duration-500",
      isActive && "scale-105"
    )}>
      {/* Glow effect */}
      <div
        className={cn(
          `absolute inset-0 ${currentColor.glow} rounded-lg blur-lg scale-102 transition-all duration-500`,
          isActive && "scale-110 opacity-80"
        )}
      />

      {/* Code window */}
      <Card
        className={cn(
          `relative bg-card/95 ${currentColor.border} shadow-2xl overflow-hidden transition-all duration-500`,
          isActive && "shadow-3xl border-opacity-80"
        )}
      >
        {/* Window controls */}
        <div className="flex items-center gap-2 p-2 border-b border-border">
          <div className="flex gap-1.5">
            <div className="w-3 h-3 rounded-full bg-destructive" />
            <div className="w-3 h-3 rounded-full bg-chart-3" />
            <div className="w-3 h-3 rounded-full bg-chart-2" />
          </div>
          <div className="ml-4">
            <AnimatePresence mode="wait">
              <motion.span
                key={filename}
                initial={{ width: 0 }}
                animate={{ width: "auto" }}
                exit={{ width: 0 }}
                transition={{ 
                  duration: 0.4, 
                  ease: "easeInOut" 
                }}
                className="text-sm text-muted-foreground inline-block overflow-hidden whitespace-nowrap border-r-2 border-current animate-pulse"
              >
                {filename}
              </motion.span>
            </AnimatePresence>
          </div>
        </div>

        {/* Code content */}
        <div className="relative py-2 font-mono text-sm bg-background/50 overflow-hidden max-h-[290px]">
          {/* Top mask */}
          <div className="absolute top-0 left-0 right-0 h-16 bg-gradient-to-b from-background via-background/80 to-transparent z-10 pointer-events-none" />

          {/* Bottom mask */}
          <div className="absolute bottom-0 left-0 right-0 h-16 bg-gradient-to-t from-background via-background/80 to-transparent z-10 pointer-events-none" />

          <div className="relative overflow-y-auto max-h-[242px] [&::-webkit-scrollbar]:w-2 [&::-webkit-scrollbar-track]:bg-transparent [&::-webkit-scrollbar-thumb]:bg-muted-foreground/20 [&::-webkit-scrollbar-thumb]:rounded-full [&::-webkit-scrollbar-thumb]:hover:bg-muted-foreground/30">{children}</div>
        </div>
      </Card>
    </div>
  );
};

interface CodeLineProps {
  line: string;
  className?: string;
  isTyping?: boolean;
  shouldAnimate?: boolean;
  isVisible?: boolean;
}

const CodeLine = ({ 
  line, 
  className, 
  isTyping = false, 
  shouldAnimate = false,
  isVisible = true
}: CodeLineProps) => {
  return (
    <motion.div 
      className={cn(
        "text-foreground leading-relaxed transition-all duration-300",
        isTyping && "bg-primary/5 rounded-sm px-1", // Destacar la línea que se está escribiendo
        className
      )}
      initial={shouldAnimate ? { opacity: 0, x: -20, scale: 0.95 } : false}
      animate={shouldAnimate ? { opacity: 1, x: 0, scale: 1 } : false}
      transition={{ 
        duration: 0.4, 
        ease: "easeOut",
        scale: { duration: 0.2 }
      }}
      style={{ 
        visibility: isVisible ? 'visible' : 'hidden',
        height: isVisible ? 'auto' : '1.5rem' // Mantener altura para evitar saltos
      }}
    >
      {line}
      {isTyping && (
        <motion.span 
          className="animate-pulse text-primary ml-1"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.2 }}
        >
          |
        </motion.span>
      )}
    </motion.div>
  );
};

// Componente para ventana de código con animación de typewriter
interface TypewriterCodeWindowProps {
  filename: string;
  color: "purple" | "blue" | "green" | "orange" | "red";
  lines: string[];
  syntax: Record<number, string>;
  isActive?: boolean;
}

const TypewriterCodeWindow = ({ 
  filename, 
  color, 
  lines, 
  syntax, 
  isActive = false 
}: TypewriterCodeWindowProps) => {
  const { visibleLines, isComplete, reset, currentLineIndex } = useLineByLineAnimation(
    lines, 
    400 // 400ms entre cada línea
  );
  const scrollContainerRef = useRef<HTMLDivElement>(null);

  // Resetear animación cuando cambie el template
  useEffect(() => {
    reset();
  }, [filename, reset]);

  // Iniciar animación cuando la ventana esté activa
  useEffect(() => {
    if (isActive) {
      reset();
    }
  }, [isActive, reset]);

  // Centrar verticalmente la línea actual
  useEffect(() => {
    if (scrollContainerRef.current && visibleLines.length > 0) {
      const container = scrollContainerRef.current;
      const containerHeight = container.clientHeight;
      const lineHeight = 24; // Altura aproximada de cada línea
      const currentLineIndex = visibleLines.length - 1;
      
      // Calcular la posición para centrar la línea actual
      const linePosition = currentLineIndex * lineHeight;
      const centerOffset = (containerHeight - lineHeight) / 2;
      const scrollTo = Math.max(0, linePosition - centerOffset);
      
      container.scrollTo({
        top: scrollTo,
        behavior: 'smooth'
      });
    }
  }, [visibleLines.length]);

  const colorClasses = {
    purple: {
      glow: "bg-purple-500/10",
      border: "border-purple-500/50",
      title: "via-purple-500",
    },
    blue: {
      glow: "bg-blue-500/10", 
      border: "border-blue-500/50",
      title: "via-blue-500",
    },
    green: {
      glow: "bg-green-500/10",
      border: "border-green-500/50", 
      title: "via-green-500",
    },
    orange: {
      glow: "bg-orange-500/10",
      border: "border-orange-500/50",
      title: "via-orange-500",
    },
    red: {
      glow: "bg-red-500/10",
      border: "border-red-500/50",
      title: "via-red-500",
    },
  };

  const currentColor = colorClasses[color];

  return (
    <div className={cn(
      "relative max-w-xl mx-auto w-full transition-all duration-500",
      isActive && "scale-105"
    )}>
      {/* Glow effect */}
      <div
        className={cn(
          `absolute inset-0 ${currentColor.glow} rounded-lg blur-lg scale-102 transition-all duration-500`,
          isActive && "scale-110 opacity-80"
        )}
      />

      {/* Code window */}
      <Card
        className={cn(
          `relative bg-card/95 ${currentColor.border} shadow-2xl overflow-hidden transition-all duration-500`,
          isActive && "shadow-3xl border-opacity-80"
        )}
      >
        {/* Window controls */}
        <div className="flex items-center gap-2 p-2 border-b border-border">
          <div className="flex gap-1.5">
            <div className="w-3 h-3 rounded-full bg-destructive" />
            <div className="w-3 h-3 rounded-full bg-chart-3" />
            <div className="w-3 h-3 rounded-full bg-chart-2" />
          </div>
          <div className="ml-4">
            <AnimatePresence mode="wait">
              <motion.span
                key={filename}
                initial={{ width: 0 }}
                animate={{ width: "auto" }}
                exit={{ width: 0 }}
                transition={{ 
                  duration: 0.4, 
                  ease: "easeInOut" 
                }}
                className="text-sm text-muted-foreground inline-block overflow-hidden whitespace-nowrap border-r-2 border-current animate-pulse"
              >
                {filename}
              </motion.span>
            </AnimatePresence>
          </div>
        </div>

        {/* Code content */}
        <div className="relative py-6 px-3 font-mono text-sm bg-background/50 overflow-hidden h-[290px]">
          {/* Top mask - altura reducida */}
          <div className="absolute top-0 left-0 right-0 h-16 bg-gradient-to-b from-background via-background/70 to-transparent z-10 pointer-events-none" />

          {/* Bottom mask - altura reducida */}
          <div className="absolute bottom-0 left-0 right-0 h-16 bg-gradient-to-t from-background via-background/70 to-transparent z-10 pointer-events-none" />

          <div ref={scrollContainerRef} className="relative overflow-y-auto h-full [&::-webkit-scrollbar]:w-2 [&::-webkit-scrollbar-track]:bg-transparent [&::-webkit-scrollbar-thumb]:bg-muted-foreground/20 [&::-webkit-scrollbar-thumb]:rounded-full [&::-webkit-scrollbar-thumb]:hover:bg-muted-foreground/30">
            {/* Renderizar todas las líneas pero solo mostrar las visibles */}
            {lines.map((line, index) => (
              <CodeLine
                key={index}
                line={line}
                className={syntax[index] || "text-foreground"}
                shouldAnimate={index < visibleLines.length}
                isTyping={index === visibleLines.length - 1 && !isComplete}
                isVisible={index < visibleLines.length}
              />
            ))}
          </div>
        </div>
      </Card>
    </div>
  );
};

// Componente para análisis de instrucciones
interface AnalysisWindowProps {
  isActive?: boolean;
  onComplete?: () => void;
}

const AnalysisWindow = ({ isActive = false, onComplete }: AnalysisWindowProps) => {
  const [currentStep, setCurrentStep] = useState(0);
  const [completedSteps, setCompletedSteps] = useState<number[]>([]);
  
  const analysisSteps = [
    "📋 Leyendo especificaciones del arquitecto...",
    "🔍 Identificando tecnologías requeridas...",
    "📁 Planificando estructura de carpetas...",
    "⚙️ Definiendo dependencias necesarias...",
    "✅ Análisis completado"
  ];

  useEffect(() => {
    if (!isActive) {
      setCurrentStep(0);
      setCompletedSteps([]);
      return;
    }
    
    const interval = setInterval(() => {
      setCurrentStep(prev => {
        const next = prev + 1;
        if (next >= analysisSteps.length) {
          // Todas las tareas completadas
          setCompletedSteps(prevSteps => [...prevSteps, prev]);
          return prev; // Mantener en la última tarea
        }
        return next;
      });
    }, 1000);

    return () => clearInterval(interval);
  }, [isActive]);

  // Marcar tareas como completadas cuando se avanza
  useEffect(() => {
    if (currentStep > 0 && !completedSteps.includes(currentStep - 1)) {
      setCompletedSteps(prev => [...prev, currentStep - 1]);
    }
  }, [currentStep, completedSteps]);

  return (
    <div className={cn(
      "relative max-w-md mx-auto w-full transition-all duration-500",
      isActive && "scale-105"
    )}>
      {/* Glow effect */}
      <div
        className={cn(
          "absolute inset-0 bg-blue-500/10 rounded-lg blur-lg scale-102 transition-all duration-500",
          isActive && "scale-110 opacity-80"
        )}
      />

      {/* Analysis window */}
      <Card
        className={cn(
          "relative bg-card/95 border-blue-500/50 shadow-2xl overflow-hidden transition-all duration-500",
          isActive && "shadow-3xl border-opacity-80"
        )}
      >
        {/* Window controls */}
        <div className="flex items-center gap-2 p-2 border-b border-border">
          <div className="flex gap-1.5">
            <div className="w-3 h-3 rounded-full bg-destructive" />
            <div className="w-3 h-3 rounded-full bg-chart-3" />
            <div className="w-3 h-3 rounded-full bg-chart-2" />
          </div>
          <div className="ml-4">
            <AnimatePresence mode="wait">
              <motion.span
                key="analysis.log"
                initial={{ width: 0 }}
                animate={{ width: "auto" }}
                exit={{ width: 0 }}
                transition={{ 
                  duration: 0.4, 
                  ease: "easeInOut" 
                }}
                className="text-sm text-muted-foreground inline-block overflow-hidden whitespace-nowrap border-r-2 border-current animate-pulse"
              >
                analysis.log
              </motion.span>
            </AnimatePresence>
          </div>
        </div>

        {/* Analysis content */}
        <div className="relative p-4 bg-background/50 overflow-hidden">
          <div className="space-y-3">
            {analysisSteps.map((step, index) => (
              <div
                key={index}
                className={cn(
                  "flex items-center gap-3 text-sm transition-all duration-500",
                  index === currentStep 
                    ? "text-blue-400 font-medium" 
                    : completedSteps.includes(index)
                      ? "text-green-400" 
                      : "text-muted-foreground"
                )}
              >
                {index === currentStep ? (
                  <Clock className="h-4 w-4 animate-spin" />
                ) : completedSteps.includes(index) ? (
                  <CheckCircle className="h-4 w-4" />
                ) : (
                  <div className="h-4 w-4 rounded-full border border-muted-foreground/30" />
                )}
                <span>{step}</span>
              </div>
            ))}
          </div>
        </div>
      </Card>
    </div>
  );
};

// Componente para creación de repositorio
interface RepositoryWindowProps {
  isActive?: boolean;
  onComplete?: () => void;
}

const RepositoryWindow = ({ isActive = false, onComplete }: RepositoryWindowProps) => {
  const [currentStep, setCurrentStep] = useState(0);
  const [completedSteps, setCompletedSteps] = useState<number[]>([]);
  
  const repositorySteps = [
    "🔗 Conectando a Bitbucket...",
    "📦 Creando repositorio 'ai-factory-frontend'...",
    "🌿 Inicializando rama main...",
    "📄 Creando README.md...",
    "⚙️ Configurando .gitignore...",
    "✅ Repositorio creado exitosamente"
  ];

  useEffect(() => {
    if (!isActive) {
      setCurrentStep(0);
      setCompletedSteps([]);
      return;
    }
    
    const interval = setInterval(() => {
      setCurrentStep(prev => {
        const next = prev + 1;
        if (next >= repositorySteps.length) {
          // Todas las tareas completadas
          setCompletedSteps(prevSteps => [...prevSteps, prev]);
          return prev; // Mantener en la última tarea
        }
        return next;
      });
    }, 1000);

    return () => clearInterval(interval);
  }, [isActive]);

  // Marcar tareas como completadas cuando se avanza
  useEffect(() => {
    if (currentStep > 0 && !completedSteps.includes(currentStep - 1)) {
      setCompletedSteps(prev => [...prev, currentStep - 1]);
    }
  }, [currentStep, completedSteps]);

  return (
    <div className={cn(
      "relative max-w-md mx-auto w-full transition-all duration-500",
      isActive && "scale-105"
    )}>
      {/* Glow effect */}
      <div
        className={cn(
          "absolute inset-0 bg-green-500/10 rounded-lg blur-lg scale-102 transition-all duration-500",
          isActive && "scale-110 opacity-80"
        )}
      />

      {/* Repository window */}
      <Card
        className={cn(
          "relative bg-card/95 border-green-500/50 shadow-2xl overflow-hidden transition-all duration-500",
          isActive && "shadow-3xl border-opacity-80"
        )}
      >
        {/* Window controls */}
        <div className="flex items-center gap-2 p-2 border-b border-border">
          <div className="flex gap-1.5">
            <div className="w-3 h-3 rounded-full bg-destructive" />
            <div className="w-3 h-3 rounded-full bg-chart-3" />
            <div className="w-3 h-3 rounded-full bg-chart-2" />
          </div>
          <div className="ml-4">
            <AnimatePresence mode="wait">
              <motion.span
                key="bitbucket-cli.log"
                initial={{ width: 0 }}
                animate={{ width: "auto" }}
                exit={{ width: 0 }}
                transition={{ 
                  duration: 0.4, 
                  ease: "easeInOut" 
                }}
                className="text-sm text-muted-foreground inline-block overflow-hidden whitespace-nowrap border-r-2 border-current animate-pulse"
              >
                bitbucket-cli.log
              </motion.span>
            </AnimatePresence>
          </div>
        </div>

        {/* Repository content */}
        <div className="relative p-4 bg-background/50 overflow-hidden">
          <div className="space-y-3">
            {repositorySteps.map((step, index) => (
              <div
                key={index}
                className={cn(
                  "flex items-center gap-3 text-sm transition-all duration-500",
                  index === currentStep 
                    ? "text-green-400 font-medium" 
                    : completedSteps.includes(index)
                      ? "text-green-500" 
                      : "text-muted-foreground"
                )}
              >
                {index === currentStep ? (
                  <GitCommit className="h-4 w-4 animate-pulse" />
                ) : completedSteps.includes(index) ? (
                  <CheckCircle className="h-4 w-4" />
                ) : (
                  <div className="h-4 w-4 rounded-full border border-muted-foreground/30" />
                )}
                <span>{step}</span>
              </div>
            ))}
          </div>
        </div>
      </Card>
    </div>
  );
};

// Componente para estado de thinking
interface ThinkingWindowProps {
  isActive?: boolean;
  onComplete?: () => void;
}

const ThinkingWindow = ({ isActive = false, onComplete }: ThinkingWindowProps) => {
  const [currentThought, setCurrentThought] = useState(0);
  const [completedThoughts, setCompletedThoughts] = useState<number[]>([]);
  
  const thinkingSteps = [
    "🧠 Recibiendo instrucciones del arquitecto...",
    "🔍 Analizando especificaciones técnicas...",
    "📋 Revisando requerimientos del proyecto...",
    "⚡ Preparando plan de implementación...",
    "🚀 Iniciando proceso de desarrollo..."
  ];

  useEffect(() => {
    if (!isActive) {
      setCurrentThought(0);
      setCompletedThoughts([]);
      return;
    }
    
    const interval = setInterval(() => {
      setCurrentThought(prev => {
        const next = prev + 1;
        if (next >= thinkingSteps.length) {
          // Todas las tareas completadas
          setCompletedThoughts(prevThoughts => [...prevThoughts, prev]);
          return prev; // Mantener en la última tarea
        }
        return next;
      });
    }, 1000);

    return () => clearInterval(interval);
  }, [isActive]);

  // Marcar tareas como completadas cuando se avanza
  useEffect(() => {
    if (currentThought > 0 && !completedThoughts.includes(currentThought - 1)) {
      setCompletedThoughts(prev => [...prev, currentThought - 1]);
    }
  }, [currentThought, completedThoughts]);

  return (
    <div className={cn(
      "relative max-w-md mx-auto w-full transition-all duration-500",
      isActive && "scale-105"
    )}>
      {/* Glow effect */}
      <div
        className={cn(
          "absolute inset-0 bg-purple-500/10 rounded-lg blur-lg scale-102 transition-all duration-500",
          isActive && "scale-110 opacity-80"
        )}
      />

      {/* Thinking window */}
      <Card
        className={cn(
          "relative bg-card/95 border-purple-500/50 shadow-2xl overflow-hidden transition-all duration-500",
          isActive && "shadow-3xl border-opacity-80"
        )}
      >
        {/* Window controls */}
        <div className="flex items-center gap-2 p-2 border-b border-border">
          <div className="flex gap-1.5">
            <div className="w-3 h-3 rounded-full bg-destructive" />
            <div className="w-3 h-3 rounded-full bg-chart-3" />
            <div className="w-3 h-3 rounded-full bg-chart-2" />
          </div>
          <div className="ml-4">
            <AnimatePresence mode="wait">
              <motion.span
                key="thinking.log"
                initial={{ width: 0 }}
                animate={{ width: "auto" }}
                exit={{ width: 0 }}
                transition={{ 
                  duration: 0.4, 
                  ease: "easeInOut" 
                }}
                className="text-sm text-muted-foreground inline-block overflow-hidden whitespace-nowrap border-r-2 border-current animate-pulse"
              >
                thinking.log
              </motion.span>
            </AnimatePresence>
          </div>
        </div>

        {/* Thinking content */}
        <div className="relative p-4 bg-background/50 overflow-hidden">
          <div className="space-y-3">
            {thinkingSteps.map((thought, index) => (
              <div
                key={index}
                className={cn(
                  "flex items-center gap-3 text-sm transition-all duration-500",
                  index === currentThought 
                    ? "text-purple-400 font-medium" 
                    : completedThoughts.includes(index)
                      ? "text-green-400" 
                      : "text-muted-foreground"
                )}
              >
                {index === currentThought ? (
                  <Brain className="h-4 w-4 animate-pulse" />
                ) : completedThoughts.includes(index) ? (
                  <CheckCircle className="h-4 w-4" />
                ) : (
                  <div className="h-4 w-4 rounded-full border border-muted-foreground/30" />
                )}
                <span>{thought}</span>
              </div>
            ))}
          </div>
        </div>
      </Card>
    </div>
  );
};

interface DeveloperDummyEnhancedProps {
  isActive?: boolean;
  onWorkStateChange?: (state: DeveloperWorkState) => void;
}

export const DeveloperDummyEnhanced = ({ 
  isActive = false, 
  onWorkStateChange 
}: DeveloperDummyEnhancedProps) => {
  const [currentTemplateIndex, setCurrentTemplateIndex] = useState(0);
  const [currentState, setCurrentState] = useState<DeveloperWorkState>("thinking");
  const [isTyping, setIsTyping] = useState(false);
  const [persistentFileStructure, setPersistentFileStructure] = useState<(FileItem | FolderStructure)[]>(getBaseFileStructure());
  const [completedStates, setCompletedStates] = useState<Set<DeveloperWorkState>>(new Set());

  // Función para remover el estado "isNew" de los archivos después de un tiempo
  const removeNewStateFromFiles = useCallback((structure: (FileItem | FolderStructure)[]): (FileItem | FolderStructure)[] => {
    return structure.map(item => {
      if (item.type === "folder") {
        const folderItem = item as FolderStructure;
        return {
          ...folderItem,
          children: removeNewStateFromFiles(folderItem.children)
        };
      } else {
        const fileItem = item as FileItem;
        return {
          ...fileItem,
          isNew: false
        };
      }
    });
  }, []);

  // Efecto para remover el estado "isNew" después de 3 segundos
  useEffect(() => {
    if (!isActive) return;

    const interval = setInterval(() => {
      setPersistentFileStructure(prev => removeNewStateFromFiles(prev));
    }, 3000);

    return () => clearInterval(interval);
  }, [isActive, removeNewStateFromFiles]);

  // Simular cambio de estados de trabajo
  useEffect(() => {
    if (!isActive) return;

    const workStates: DeveloperWorkState[] = [
      "thinking",
      "analyzing-requirements",
      "creating-repository", 
      "setting-up-structure",
      "installing-dependencies",
      "implementing-components",
      "configuring-services",
      "writing-tests",
      "documenting-code",
      "pushing-to-bitbucket"
    ];

    let stateIndex = 0;
    let timeoutId: NodeJS.Timeout;
    const currentCompletedStates = new Set<DeveloperWorkState>();

    const scheduleNextState = () => {
      const newState = workStates[stateIndex];
      setCurrentState(newState);
      onWorkStateChange?.(newState);
      
      // Agregar archivos para el estado actual si no se han agregado antes
      if (!currentCompletedStates.has(newState) && newState !== "thinking" && newState !== "analyzing-requirements" && newState !== "creating-repository") {
        const filesToAdd = getFilesForState(newState);
        if (filesToAdd.length > 0) {
          setPersistentFileStructure(prev => addFilesToStructure(prev, filesToAdd));
          currentCompletedStates.add(newState);
          setCompletedStates(new Set(currentCompletedStates));
        }
      }
      
      // Cambiar template de código basado en el estado (solo para estados que no son thinking)
      if (newState !== "thinking" && newState !== "analyzing-requirements" && newState !== "creating-repository") {
        const relevantTemplates = codeTemplates.filter(t => t.workState === newState);
        if (relevantTemplates.length > 0) {
          const randomTemplate = relevantTemplates[Math.floor(Math.random() * relevantTemplates.length)];
          const templateIndex = codeTemplates.findIndex(t => t.id === randomTemplate.id);
          setCurrentTemplateIndex(templateIndex);
        }
      }

      // Avanzar al siguiente estado
      stateIndex = (stateIndex + 1) % workStates.length;

      // Determinar la duración basada en el estado actual
      let duration = 4000; // Duración por defecto
      
      if (newState === "thinking") {
        duration = 5000; // 5 segundos para thinking
      } else if (newState === "analyzing-requirements") {
        duration = 5000; // 5 segundos para análisis
      } else if (newState === "creating-repository") {
        duration = 5000; // 5 segundos para creación de repo
      } else {
        // Para estados con templates de código, usar la duración del template
        const relevantTemplates = codeTemplates.filter(t => t.workState === newState);
        if (relevantTemplates.length > 0) {
          const randomTemplate = relevantTemplates[Math.floor(Math.random() * relevantTemplates.length)];
          duration = randomTemplate.duration;
        }
      }

      // Programar el siguiente cambio de estado
      timeoutId = setTimeout(scheduleNextState, duration);
    };

    // Iniciar el primer estado
    scheduleNextState();

    return () => {
      if (timeoutId) {
        clearTimeout(timeoutId);
      }
    };
  }, [isActive, onWorkStateChange]);

  // Efecto para reiniciar el ciclo cuando se complete
  useEffect(() => {
    if (!isActive) return;

    // Reiniciar todo cuando se complete un ciclo completo
    const resetInterval = setInterval(() => {
      setPersistentFileStructure(getBaseFileStructure());
      setCompletedStates(new Set());
    }, 60000); // Reiniciar cada 60 segundos (tiempo aproximado de un ciclo completo)

    return () => clearInterval(resetInterval);
  }, [isActive]);

  // Simular efecto de escritura
  useEffect(() => {
    if (!isActive) return;

    const typingInterval = setInterval(() => {
      setIsTyping(true);
      setTimeout(() => setIsTyping(false), 1000);
    }, 2000);

    return () => clearInterval(typingInterval);
  }, [isActive]);

  const currentTemplate = codeTemplates[currentTemplateIndex];

  return (
    <div className="h-full bg-background flex overflow-hidden">
      {/* File Explorer Sidebar */}
      <div className="w-80 bg-sidebar/50 border-r border-sidebar-border p-2 overflow-y-auto [&::-webkit-scrollbar]:w-2 [&::-webkit-scrollbar-track]:bg-transparent [&::-webkit-scrollbar-thumb]:bg-muted-foreground/20 [&::-webkit-scrollbar-thumb]:rounded-full [&::-webkit-scrollbar-thumb]:hover:bg-muted-foreground/30">
        <div className="space-y-1">
          {persistentFileStructure.map((item, index) => (
            <FileExplorerItem key={index} item={item} />
          ))}
        </div>

        <Separator className="my-4 bg-sidebar-border" />

        <div className="text-xs text-muted-foreground">
          <div className="flex items-center gap-2">
            <FileText className="h-3 w-3" />
            <span>package.json</span>
            <Badge
              variant="secondary"
              className="bg-chart-2/20 text-chart-2 border-chart-2/30 text-xs px-1.5 py-0.5 ml-auto"
            >
              +75
            </Badge>
          </div>
        </div>
      </div>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col items-center justify-center p-2 overflow-hidden">
        <AnimatePresence mode="wait" initial={false}>
          <motion.div
            key={currentState}
            variants={pushVariants}
            initial="enter"
            animate="center"
            exit="exit"
            transition={{
              duration: 0.4,
              ease: [0.25, 0.46, 0.45, 0.94], // easeOutQuart
            }}
            className="w-full max-w-xl flex flex-col items-center gap-6"
          >
            {/* Ventana de contenido */}
            <div className="w-full">
              {/* Ventana especial para thinking */}
              {currentState === "thinking" && (
                <ThinkingWindow isActive={isActive} />
              )}
              
              {/* Ventana especial para análisis de instrucciones */}
              {currentState === "analyzing-requirements" && (
                <AnalysisWindow isActive={isActive} />
              )}
              
              {/* Ventana especial para creación de repositorio */}
              {currentState === "creating-repository" && (
                <RepositoryWindow isActive={isActive} />
              )}
              
              {/* Code Window Principal para otros estados */}
              {currentState !== "thinking" && currentState !== "analyzing-requirements" && currentState !== "creating-repository" && (
                <TypewriterCodeWindow 
                  filename={currentTemplate.filename} 
                  color={currentTemplate.color}
                  lines={currentTemplate.lines}
                  syntax={currentTemplate.syntax}
                  isActive={isActive}
                />
              )}
            </div>
            
            {/* Title - ahora sincronizado con la ventana */}
            <div className="text-center h-8 flex items-center justify-center">
              <motion.h2
                variants={pushVariants}
                initial="enter"
                animate="center"
                exit="exit"
                transition={{
                  duration: 0.4,
                  ease: [0.25, 0.46, 0.45, 0.94], // easeOutQuart
                }}
                className={cn(
                  "text-xl font-semibold bg-gradient-to-r from-foreground to-foreground bg-clip-text text-transparent animate-[shimmer_4s_ease-in-out_infinite] bg-[length:200%_100%]",
                  currentState === "thinking" && "bg-gradient-to-r from-foreground via-purple-500 to-foreground",
                  currentState === "analyzing-requirements" && "bg-gradient-to-r from-foreground via-blue-500 to-foreground",
                  currentState === "creating-repository" && "bg-gradient-to-r from-foreground via-green-500 to-foreground",
                  currentState === "setting-up-structure" && "bg-gradient-to-r from-foreground via-blue-500 to-foreground",
                  currentState === "installing-dependencies" && "bg-gradient-to-r from-foreground via-purple-500 to-foreground",
                  currentState === "implementing-components" && "bg-gradient-to-r from-foreground via-orange-500 to-foreground",
                  currentState === "configuring-services" && "bg-gradient-to-r from-foreground via-green-500 to-foreground",
                  currentState === "writing-tests" && "bg-gradient-to-r from-foreground via-red-500 to-foreground",
                  currentState === "documenting-code" && "bg-gradient-to-r from-foreground via-orange-500 to-foreground",
                  currentState === "pushing-to-bitbucket" && "bg-gradient-to-r from-foreground via-green-500 to-foreground"
                )}
              >
                {workStateTitles[currentState]}
              </motion.h2>
            </div>
          </motion.div>
        </AnimatePresence>
      </div>
    </div>
  );
};
