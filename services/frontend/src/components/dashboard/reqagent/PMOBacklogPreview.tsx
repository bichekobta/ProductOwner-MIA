'use client';

import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Separator } from '@/components/ui/separator';
import { cn } from '@/lib/utils';
import { CheckCircle2, ClipboardList, Layers, ListChecks } from 'lucide-react';

interface TechnicalTask {
  title: string;
  description?: string;
  type?: string;
  estimate_hours?: number;
  estimateHours?: number;
}

interface UserStory {
  title: string;
  description?: string;
  acceptance_criteria?: string[];
  acceptanceCriteria?: string[];
  priority?: string;
  estimate_story_points?: number;
  estimateStoryPoints?: number;
  technical_tasks?: TechnicalTask[];
  technicalTasks?: TechnicalTask[];
}

interface Epic {
  name: string;
  description?: string;
  business_value?: string;
  businessValue?: string;
  user_stories?: UserStory[];
  userStories?: UserStory[];
}

interface BacklogUpdatePayload {
  overview?: string;
  stakeholders?: string[];
  constraints?: string[];
  risks?: string[];
  epics?: Epic[];
  open_questions?: string[];
  openQuestions?: string[];
  total_epics?: number;
  total_stories?: number;
  total_tasks?: number;
}

interface PMOBacklogPreviewProps {
  backlog: BacklogUpdatePayload;
}

const SectionTitle = ({ title }: { title: string }) => (
  <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
    {title}
  </p>
);

export default function PMOBacklogPreview({ backlog }: PMOBacklogPreviewProps) {
  const stats = [
    {
      label: 'Épicas',
      value: backlog.total_epics ?? backlog.epics?.length ?? 0,
      icon: Layers
    },
    {
      label: 'Historias',
      value:
        backlog.total_stories ??
        backlog.epics?.reduce(
          (total, epic) => total + (epic.user_stories?.length ?? epic.userStories?.length ?? 0),
          0
        ) ??
        0,
      icon: ListChecks
    },
    {
      label: 'Tareas técnicas',
      value:
        backlog.total_tasks ??
        backlog.epics?.reduce((epicTotal, epic) => {
          const stories = epic.user_stories ?? epic.userStories ?? [];
          return (
            epicTotal +
            stories.reduce((storyTotal, story) => {
              const tasks = story.technical_tasks ?? story.technicalTasks ?? [];
              return storyTotal + tasks.length;
            }, 0)
          );
        }, 0) ??
        0,
      icon: ClipboardList
    }
  ];

  return (
    <div className="h-full w-full flex flex-col bg-background">
      <ScrollArea className="flex-1">
        <div className="max-w-6xl mx-auto px-6 py-10 space-y-8">
          <div className="text-center space-y-4">
            <div className="flex justify-center">
              <div className="w-20 h-20 rounded-full bg-gradient-to-br from-yellow-500/20 to-yellow-600/20 flex items-center justify-center">
                <ClipboardList className="w-10 h-10 text-yellow-500" />
              </div>
            </div>
            <div className="space-y-2">
              <h2 className="text-3xl font-bold text-foreground">PO - Conversación Activa</h2>
              <p className="text-lg text-muted-foreground">
                Estamos consolidando el backlog con la información obtenida en el chat.
              </p>
            </div>
          </div>

          <div className="grid gap-4 md:grid-cols-3">
            {stats.map((stat) => (
              <Card key={stat.label} className="border-muted bg-card/80">
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                  <CardTitle className="text-sm font-medium text-muted-foreground">
                    {stat.label}
                  </CardTitle>
                  <stat.icon className="w-4 h-4 text-muted-foreground" />
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold">{stat.value}</div>
                </CardContent>
              </Card>
            ))}
          </div>
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-xl font-semibold">Épicas y Historias</h3>
              <p className="text-sm text-muted-foreground">
                Última actualización recibida desde el asistente PO.
              </p>
            </div>

            {(backlog.epics ?? []).length === 0 ? (
              <Card className="border-muted bg-card/60">
                <CardContent className="py-10 text-center text-muted-foreground">
                  Aún no se han generado épicas. Continua la conversación para obtener más detalles.
                </CardContent>
              </Card>
            ) : (
              <div className="space-y-4">
                {(backlog.epics ?? []).map((epic, epicIndex) => (
                  <EpicCard key={`${epic.name}-${epicIndex}`} epic={epic} />
                ))}
              </div>
            )}
          </div>
        </div>
      </ScrollArea>
    </div>
  );
}

function EpicCard({ epic }: { epic: Epic }) {
  const stories = epic.user_stories ?? epic.userStories ?? [];

  return (
    <Card className="border-muted bg-card/80">
      <CardHeader className="gap-2">
        <div className="flex items-start justify-between gap-4">
          <div>
            <CardTitle className="text-lg">{epic.name}</CardTitle>
            {epic.description && (
              <CardDescription className="text-sm mt-1 leading-relaxed">{epic.description}</CardDescription>
            )}
          </div>
          <Badge variant="secondary">{stories.length} historias</Badge>
        </div>
        {epic.business_value && (
          <p className="text-sm text-muted-foreground">
            <span className="font-medium text-foreground">Valor de negocio:</span> {epic.business_value}
          </p>
        )}
      </CardHeader>
      <Separator className="opacity-60" />
      <CardContent className="p-0">
        {stories.length === 0 ? (
          <div className="px-6 py-8 text-center text-sm text-muted-foreground">
            Agrega más detalles en el chat para generar historias de usuario.
          </div>
        ) : (
          stories.map((story, storyIndex) => (
            <StoryCard key={`${story.title}-${storyIndex}`} story={story} isLast={storyIndex === stories.length - 1} />
          ))
        )}
      </CardContent>
    </Card>
  );
}

interface StoryCardProps {
  story: UserStory;
  isLast: boolean;
}

function StoryCard({ story, isLast }: StoryCardProps) {
  const acceptanceCriteria = story.acceptance_criteria ?? story.acceptanceCriteria ?? [];
  const technicalTasks = story.technical_tasks ?? story.technicalTasks ?? [];
  const estimate = story.estimate_story_points ?? story.estimateStoryPoints;

  return (
    <div className={cn('px-6 py-5 space-y-4', !isLast && 'border-b border-border/60')}>
      <div className="space-y-1">
        <SectionTitle title="Historia de Usuario" />
        <h4 className="text-base font-semibold text-foreground">{story.title}</h4>
        {story.description && <p className="text-sm text-muted-foreground">{story.description}</p>}
      </div>

      {(story.priority || estimate) && (
        <div className="flex flex-wrap gap-2">
          {story.priority && (
            <Badge variant="outline" className="text-xs uppercase tracking-wide">
              Prioridad · {story.priority}
            </Badge>
          )}
          {typeof estimate === 'number' && (
            <Badge variant="outline" className="text-xs uppercase tracking-wide">
              {estimate} pts
            </Badge>
          )}
        </div>
      )}

      {acceptanceCriteria.length > 0 && (
        <div className="space-y-2">
          <SectionTitle title="Criterios de aceptación" />
          <ul className="space-y-2 text-sm text-muted-foreground">
            {acceptanceCriteria.map((criteria, index) => (
              <li key={`${criteria}-${index}`} className="flex items-start gap-2">
                <CheckCircle2 className="w-4 h-4 text-green-500 mt-0.5 shrink-0" />
                <span>{criteria}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {technicalTasks.length > 0 && (
        <div className="space-y-2">
          <SectionTitle title="Tareas técnicas" />
          <div className="grid gap-3 md:grid-cols-2">
            {technicalTasks.map((task, index) => (
              <div key={`${task.title}-${index}`} className="rounded-lg border bg-background p-3 space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <p className="text-sm font-medium text-foreground">{task.title}</p>
                  {task.type && (
                    <Badge variant="secondary" className="text-[10px] uppercase tracking-wide">
                      {task.type}
                    </Badge>
                  )}
                </div>
                {task.description && <p className="text-xs text-muted-foreground">{task.description}</p>}
                {(task.estimate_hours ?? task.estimateHours) && (
                  <p className="text-xs text-muted-foreground">
                    Estimado: {task.estimate_hours ?? task.estimateHours} h
                  </p>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
