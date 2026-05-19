# AGENTS.md

This file provides guidance to Claude Code, Cursor IDE, Gemini CLI, Windsurf, etc. when working with code in this repository.

## Development Commands

- **Development server**: `npm run dev` - Runs Next.js dev server with Turbopack
- **Build**: `npm run build` - Creates production build with Turbopack
- **Start production**: `npm start` - Starts production server
- **Lint**: `npm run lint` - Runs ESLint for code quality

## Project Architecture

This is a **ReqAgent Frontend** - a Next.js 15 project with TypeScript using the App Router architecture. The project follows modern React patterns with these key technologies:

### Tech Stack
- **Framework**: Next.js 15.5.3 with App Router and Turbopack
- **Language**: TypeScript with strict mode
- **Styling**: TailwindCSS v4 with CSS variables
- **UI Components**: Shadcn/ui components with Radix UI primitives
- **State Management**: Zustand v5
- **Data Fetching**: TanStack Query (React Query) v5
- **HTTP Client**: Axios
- **Animations**: Framer Motion v12
- **Icons**: Lucide React
- **File Uploads**: React Dropzone
- **Utilities**: Class Variance Authority, clsx, tailwind-merge

### Project Structure
```
src/
├── app/                    # Next.js App Router pages and layouts
│   └── (protected)/        # Protected routes requiring authentication
│       └── dashboard/      # Dashboard pages
│           ├── reqagent/   # ReqAgent feature pages
│           └── proyectos/  # Projects feature pages
├── components/             # Reusable UI components
│   ├── dashboard/          # Dashboard-specific components
│   ├── project/            # Project-related components
│   ├── providers/          # Context providers
│   └── ui/                 # Shadcn/ui base components
├── hooks/                  # Custom React hooks
├── lib/                    # Utility functions (utils.ts for cn() helper)
├── store/                  # Zustand state management stores
└── types/                  # TypeScript type definitions
```

### Key Configuration
- Uses TypeScript paths mapping (`@/*` → `./src/*`)
- Shadcn/ui configured with Radix UI primitives
- ESLint v9 with Next.js config
- TailwindCSS v4 with PostCSS
- Turbopack enabled for faster development builds

### Development Notes
- Component library uses shadcn/ui components with Lucide icons
- Tailwind utilities combined using `cn()` helper (clsx + tailwind-merge)
- State management handled by Zustand stores
- API calls managed through TanStack Query with Axios
- Animations implemented with Framer Motion
- File handling through React Dropzone
- Protected routes structure for authentication
- Dashboard-centric application with ReqAgent and Projects features