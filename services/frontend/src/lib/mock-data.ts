// ============ MOCK DIAGRAMAS MERMAID ============

export const mockDiagrams = {
  architecture: `graph TD
    A[Frontend - Next.js] -->|API REST| B[API Gateway]
    B -->|Auth| C[Auth Service]
    B -->|Data| D[Business Logic]
    D -->|Query| E[(PostgreSQL)]
    D -->|Cache| F[(Redis)]
    B -->|Queue| G[Message Queue]
    G -->|Process| H[Worker Services]`,
  
  database: `erDiagram
    USER ||--o{ PROJECT : owns
    USER {
        string id PK
        string email
        string name
        datetime created_at
    }
    PROJECT ||--o{ TASK : contains
    PROJECT {
        string id PK
        string name
        string description
        string owner_id FK
    }
    TASK {
        string id PK
        string title
        string status
        string priority
        string project_id FK
    }`,
  
  sequence: `sequenceDiagram
    participant U as Usuario
    participant F as Frontend
    participant A as API Gateway
    participant D as Database
    
    U->>F: Login
    F->>A: POST /auth/login
    A->>D: Verificar credenciales
    D-->>A: Usuario válido
    A-->>F: Token JWT
    F-->>U: Redirigir a Dashboard`,
  
  component: `graph LR
    A[App] --> B[Dashboard Layout]
    B --> C[Sidebar]
    B --> D[Main Content]
    D --> E[Workspace]
    E --> F[Chat]
    E --> G[Agent Views]
    G --> H[PMO View]
    G --> I[Architect View]
    G --> J[Developer View]`,
};

export const mockCodeFiles: Record<string, { language: string; code: string }> = {
  'apps/frontend/app/layout.tsx': {
    language: 'typescript',
    code: `import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AI Factory",
  description: "Collaborative AI Workspace",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="es" className="dark" suppressHydrationWarning>
      <body className="antialiased bg-gray-950 text-white">
        {children}
      </body>
    </html>
  );
}`,
  },
  'apps/frontend/app/page.tsx': {
    language: 'typescript',
    code: `'use client';

export default function Home() {
  return (
    <main className="flex items-center justify-center min-h-screen">
      <div className="text-center">
        <h1 className="text-4xl font-bold mb-4">
          🚀 AI Factory
        </h1>
        <p className="text-gray-400">
          Espacio de Trabajo Colaborativo
        </p>
      </div>
    </main>
  );
}`,
  },
  'apps/api-gateway/app/main.py': {
    language: 'python',
    code: `from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="AI Factory API")

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
async def root():
    return {"message": "AI Factory API is running"}

@app.get("/health")
async def health_check():
    return {"status": "healthy"}`,
  },
  'README.md': {
    language: 'markdown',
    code: `# AI Factory - Monorepo

Sistema colaborativo con agentes de IA.

## Estructura del proyecto

\`\`\`
apps/
├── frontend/   # Next.js 16 + React 19
└── api-gateway/ # FastAPI
\`\`\`

## Tecnologías

- Frontend: Next.js, TailwindCSS, TypeScript
- Backend: FastAPI, Python 3.11+
- Autenticación: JWT con cookies`,
  },
};

export const mockFileStructure = [
  {
    name: 'apps',
    type: 'folder' as const,
    children: [
      {
        name: 'frontend',
        type: 'folder' as const,
        children: [
          {
            name: 'app',
            type: 'folder' as const,
            children: [
              { name: 'layout.tsx', type: 'file' as const },
              { name: 'page.tsx', type: 'file' as const },
              { name: 'globals.css', type: 'file' as const },
            ],
          },
          { name: 'package.json', type: 'file' as const },
          { name: 'next.config.ts', type: 'file' as const },
        ],
      },
      {
        name: 'api-gateway',
        type: 'folder' as const,
        children: [
          {
            name: 'app',
            type: 'folder' as const,
            children: [
              { name: 'main.py', type: 'file' as const },
              { name: '__init__.py', type: 'file' as const },
            ],
          },
          { name: 'requirements.txt', type: 'file' as const },
        ],
      },
    ],
  },
  { name: 'README.md', type: 'file' as const },
  { name: '.gitignore', type: 'file' as const },
];
