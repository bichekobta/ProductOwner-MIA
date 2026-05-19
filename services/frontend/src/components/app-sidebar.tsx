"use client"

import * as React from "react"
import {
  Bot,
  FileText,
  Settings2,
  // Users,  // 🚫 Comentado - solo se usaba para Teams
  BarChart3,
  MessageSquare,
  Database,
  Shield,
  // Target,  // 🚫 Comentado - solo se usaba para Teams
} from "lucide-react"

import { NavMain } from "@/components/nav-main"
import { NavUser } from "@/components/nav-user"
// import { TeamSwitcher } from "@/components/team-switcher"  // 🚫 Comentado - Teams deshabilitado
import { CreateProjectDialog } from "@/components/project/create-project-dialog"
import { useProjectStore } from "@/store/project-store"
import { getCurrentUser } from "@/lib/auth"
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarHeader,
  SidebarRail,
  SidebarGroup,
  SidebarGroupLabel,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
} from "@/components/ui/sidebar"

// Navigation data structure
const data = {
  // 🚫 TEAMS DESHABILITADO
  // teams: [
  //   {
  //     name: "AI Factory Pro",
  //     logo: Bot,
  //     plan: "Enterprise",
  //   },
  //   {
  //     name: "AI Factory Team",
  //     logo: Users,
  //     plan: "Team",
  //   },
  //   {
  //     name: "AI Factory Free",
  //     logo: Target,
  //     plan: "Free",
  //   },
  // ],
  navMain: [
    {
      title: "Proyectos",
      url: "/dashboard/proyectos",
      icon: Bot,
      isActive: true,
      items: [
        {
          title: "Nuevo Proyecto",
          url: "#",
          isAction: true,
        },
      ],
    },
    // TODO: Implementar páginas de Requerimientos
    // {
    //   title: "Requerimientos",
    //   url: "/requerimientos",
    //   icon: FileText,
    //   items: [
    //     {
    //       title: "Nuevo Requerimiento",
    //       url: "/requerimientos/nuevo",
    //     },
    //     {
    //       title: "Lista de Requerimientos",
    //       url: "/requerimientos/lista",
    //     },
    //     {
    //       title: "Plantillas",
    //       url: "/requerimientos/plantillas",
    //     },
    //   ],
    // },
    // TODO: Implementar páginas de Análisis
    // {
    //   title: "Análisis",
    //   url: "/analisis",
    //   icon: BarChart3,
    //   items: [
    //     {
    //       title: "Reportes",
    //       url: "/analisis/reportes",
    //     },
    //     {
    //       title: "Métricas",
    //       url: "/analisis/metricas",
    //     },
    //     {
    //       title: "Tendencias",
    //       url: "/analisis/tendencias",
    //     },
    //   ],
    // },
    // 🔐 Configuración e Integraciones
    {
      title: "Configuración",
      url: "/dashboard/configuracion",
      icon: Settings2,
      items: [
        {
          title: "Integraciones",
          url: "/dashboard/configuracion/integraciones",
        },
      ],
    },
  ],
  projects: [
    {
      name: "Proyecto Alpha",
      url: "/proyectos/alpha",
      icon: Database,
    },
    {
      name: "Proyecto Beta",
      url: "/proyectos/beta",
      icon: MessageSquare,
    },
    {
      name: "Proyecto Gamma",
      url: "/proyectos/gamma",
      icon: Shield,
    },
  ],
}

export function AppSidebar({ ...props }: React.ComponentProps<typeof Sidebar>) {
  const [isCreateDialogOpen, setIsCreateDialogOpen] = React.useState(false);
  const { projects } = useProjectStore();

  // Obtener usuario autenticado actual
  const currentUser = getCurrentUser();
  const userData = {
    name: currentUser?.name || "Usuario",
    email: currentUser?.email || "usuario@example.com",
    avatar: "/avatars/reqagent.jpg",
  };

  // Obtener los 3 proyectos más recientes
  const recentProjects = projects
    .sort((a, b) => {
      const dateA = typeof a.createdAt === 'string' ? new Date(a.createdAt) : a.createdAt;
      const dateB = typeof b.createdAt === 'string' ? new Date(b.createdAt) : b.createdAt;
      return dateB.getTime() - dateA.getTime();
    })
    .slice(0, 3);

  // Convertir proyectos recientes al formato esperado por NavProjects
  const dynamicProjects = recentProjects.map((project) => ({
    name: project.name,
    url: `/dashboard/reqagent?project=${project.id}`,
    icon: Database,
  }));

  const handleActionClick = (action: string) => {
    if (action === "Nuevo Proyecto") {
      setIsCreateDialogOpen(true);
    }
  };

  return (
    <>
      <Sidebar collapsible="icon" {...props}>
        <SidebarHeader>
          {/* 🚫 TEAMS DESHABILITADO */}
          {/* <TeamSwitcher teams={data.teams} /> */}
        </SidebarHeader>
        <SidebarContent>
          <NavMain items={data.navMain} onActionClick={handleActionClick} />
          {dynamicProjects.length > 0 && (
            <SidebarGroup className="group-data-[collapsible=icon]:hidden">
              <SidebarGroupLabel>Proyectos Recientes</SidebarGroupLabel>
              <SidebarMenu>
                {dynamicProjects.map((project) => (
                  <SidebarMenuItem key={project.name}>
                    <SidebarMenuButton asChild>
                      <a href={project.url}>
                        <project.icon />
                        <span>{project.name}</span>
                      </a>
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                ))}
              </SidebarMenu>
            </SidebarGroup>
          )}
        </SidebarContent>
        <SidebarFooter>
          <NavUser user={userData} />
        </SidebarFooter>
        <SidebarRail />
      </Sidebar>
      
      <CreateProjectDialog 
        isOpen={isCreateDialogOpen} 
        onClose={() => setIsCreateDialogOpen(false)} 
      />
    </>
  )
}
