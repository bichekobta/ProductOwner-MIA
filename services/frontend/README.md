# ReqAgent Frontend

A modern web application for managing requirements and projects, built with Next.js 15 and TypeScript.

## Features

- **Dashboard Interface**: Comprehensive dashboard for project and requirement management
- **ReqAgent Integration**: Specialized tools for requirement analysis and processing
- **Project Management**: Create and manage projects with intuitive interfaces
- **File Upload Support**: Drag-and-drop file handling with React Dropzone
- **Responsive Design**: Mobile-first design with TailwindCSS
- **Modern UI Components**: Built with Shadcn/ui and Radix UI primitives

## Tech Stack

- **Framework**: Next.js 15.5.3 with App Router and Turbopack
- **Language**: TypeScript
- **Styling**: TailwindCSS v4
- **UI Components**: Shadcn/ui with Radix UI
- **State Management**: Zustand
- **Data Fetching**: TanStack Query (React Query)
- **HTTP Client**: Axios
- **Animations**: Framer Motion
- **Icons**: Lucide React

## Getting Started

### Prerequisites

- Node.js 18+
- npm, yarn, pnpm, or bun

### Installation

1. Clone the repository
2. Install dependencies:

```bash
npm install
```

3. Start the development server:

```bash
npm run dev
```

4. Open [http://localhost:3000](http://localhost:3000) with your browser to see the application.

## Available Scripts

- `npm run dev` - Start development server with Turbopack
- `npm run build` - Build the application for production
- `npm start` - Start the production server
- `npm run lint` - Run ESLint for code quality checks

## Project Structure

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
├── lib/                    # Utility functions
├── store/                  # Zustand state management stores
└── types/                  # TypeScript type definitions
```

## Development

### Local Development
```bash
npm run dev

# or with Docker (from project root)
docker compose up frontend --build
```

### Docker Production Build
```bash
# From project root
docker compose up frontend -d --build

# Development mode
FRONTEND_TARGET=dev docker compose up frontend --build
```

See [DOCKER.md](DOCKER.md) for detailed Docker setup and multi-stage build documentation.

This project uses modern development practices:

- **TypeScript**: Strict mode enabled for better type safety
- **ESLint**: Code quality and consistency
- **Turbopack**: Fast bundling and hot reloading
- **Component Architecture**: Modular, reusable components
- **Protected Routes**: Authentication-based route protection

## Key Dependencies

- **UI Framework**: Next.js 15 with React 19
- **Styling**: TailwindCSS with utility classes
- **Components**: Shadcn/ui for consistent design system
- **State**: Zustand for lightweight state management
- **Data Fetching**: TanStack Query for server state
- **File Handling**: React Dropzone for file uploads
- **Animations**: Framer Motion for smooth interactions
