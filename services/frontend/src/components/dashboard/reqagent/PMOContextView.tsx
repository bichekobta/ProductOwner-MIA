'use client';

import {
  AlertTriangle,
  ClipboardList,
  FileQuestion,
  HelpCircle,
  ListChecks,
  Target,
  TrendingUp,
  Users
} from 'lucide-react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { ScrollArea } from '@/components/ui/scroll-area';
import type { LucideIcon } from 'lucide-react';

interface RiskEntry {
  description?: string;
  impact?: string;
  probability?: string;
  mitigation?: string;
  [key: string]: unknown;
}

interface PMOContextViewProps {
  backlog: {
    overview?: string;
    business_objective?: string;
    target_users?: string;
    success_metrics?: string;
    stakeholders?: Array<string | Record<string, unknown>>;
    constraints?: Array<string | Record<string, unknown>>;
    risks?: Array<string | RiskEntry>;
    open_questions?: Array<string | Record<string, unknown>>;
    openQuestions?: Array<string | Record<string, unknown>>;
    update_reason?: string;
    total_epics?: number;
    total_stories?: number;
    total_tasks?: number;
  };
}

const fallbackLabel = 'Aún no se ha registrado información. Continúa la conversación para completarlo.';

const normalizeList = (value?: Array<string | Record<string, unknown>> | null): string[] => {
  if (!value) {
    return [];
  }
  return value
    .map((entry) => {
      if (typeof entry === 'string') {
        return entry.trim();
      }
      if (entry && typeof entry === 'object') {
        const candidate =
          (entry.name as string | undefined) ??
          (entry.title as string | undefined) ??
          (entry.description as string | undefined);
        return candidate ? candidate.trim() : '';
      }
      return '';
    })
    .filter(Boolean);
};

const normalizeRisks = (value?: Array<string | RiskEntry>): RiskEntry[] => {
  if (!value) {
    return [];
  }
  return value
    .map((risk) => {
      if (typeof risk === 'string') {
        return { description: risk };
      }
      if (risk && typeof risk === 'object') {
        return risk;
      }
      return null;
    })
    .filter(Boolean) as RiskEntry[];
};

export default function PMOContextView({ backlog }: PMOContextViewProps) {
  const stakeholders = normalizeList(backlog.stakeholders);
  const constraints = normalizeList(backlog.constraints);
  const openQuestions = normalizeList(backlog.open_questions ?? backlog.openQuestions);
  const risks = normalizeRisks(backlog.risks);

  const summaryCards = [
    {
      title: 'Objetivo del Proyecto',
      value: backlog.business_objective,
      placeholder: 'Describe qué busca lograr el proyecto.',
      icon: Target
    },
    {
      title: 'Usuarios Objetivo',
      value: backlog.target_users,
      placeholder: '¿Quiénes serán los usuarios finales?',
      icon: Users
    },
    {
      title: 'Métricas de Éxito',
      value: backlog.success_metrics,
      placeholder: 'Define cómo medirás el impacto del proyecto.',
      icon: TrendingUp
    }
  ];

  const contextTotals = [
    { label: 'Épicas', value: backlog.total_epics ?? 0 },
    { label: 'Historias', value: backlog.total_stories ?? 0 },
    { label: 'Tareas técnicas', value: backlog.total_tasks ?? 0 }
  ];

  const hasAnyContext =
    summaryCards.some((card) => card.value && card.value.trim().length > 0) ||
    stakeholders.length > 0 ||
    constraints.length > 0 ||
    risks.length > 0 ||
    openQuestions.length > 0 ||
    (backlog.overview && backlog.overview.trim().length > 0);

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
              <h2 className="text-3xl font-bold text-foreground">Contexto del negocio</h2>
              <p className="text-lg text-muted-foreground">
                El PM consolida objetivos, usuarios, riesgos y preguntas abiertas a medida que avanzas en la conversación.
              </p>
            </div>
          </div>

          <Card className="border-muted bg-card/80">
            <CardHeader className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
              <div>
                <CardTitle className="text-xl">Resumen ejecutivo</CardTitle>
                <CardDescription>
                  Mantén actualizado el resumen general para que el equipo comprenda el propósito del proyecto.
                </CardDescription>
              </div>
              <div className="flex gap-2">
                {contextTotals.map((stat) => (
                  <div key={stat.label} className="text-center">
                    <p className="text-xs uppercase tracking-wide text-muted-foreground">{stat.label}</p>
                    <p className="text-2xl font-semibold text-foreground">{stat.value}</p>
                  </div>
                ))}
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="p-4 rounded-lg bg-muted/50">
                {backlog.overview ? (
                  <p className="text-sm leading-relaxed text-muted-foreground">{backlog.overview}</p>
                ) : (
                  <p className="text-sm text-muted-foreground">{fallbackLabel}</p>
                )}
              </div>
              <div className="grid gap-4 md:grid-cols-3">
                {summaryCards.map((card) => (
                  <Card key={card.title} className="border border-dashed border-muted">
                    <CardHeader className="pb-3">
                      <div className="flex items-center gap-2 text-sm font-semibold text-foreground">
                        <card.icon className="w-4 h-4 text-muted-foreground" />
                        {card.title}
                      </div>
                    </CardHeader>
                    <CardContent>
                      {card.value ? (
                        <p className="text-sm text-muted-foreground leading-relaxed">{card.value}</p>
                      ) : (
                        <p className="text-sm text-muted-foreground/70">{card.placeholder}</p>
                      )}
                    </CardContent>
                  </Card>
                ))}
              </div>
            </CardContent>
          </Card>

          <div className="grid gap-6 lg:grid-cols-2">
            <ContextListCard
              title="Stakeholders"
              icon={Users}
              items={stakeholders}
              emptyLabel="Describe quiénes participan o se ven impactados por el proyecto."
            />
            <ContextListCard
              title="Restricciones"
              icon={ListChecks}
              items={constraints}
              emptyLabel="Incluye presupuesto, tiempos o lineamientos técnicos relevantes."
            />
          </div>

          <Card className="border-muted bg-card/80">
            <CardHeader className="flex flex-row items-center gap-2">
              <AlertTriangle className="w-5 h-5 text-yellow-600" />
              <div>
                <CardTitle>Mapa de riesgos</CardTitle>
                <CardDescription>Identifica riesgos con su impacto, probabilidad y planes de mitigación.</CardDescription>
              </div>
            </CardHeader>
            <CardContent>
              {risks.length === 0 ? (
                <p className="text-sm text-muted-foreground">{fallbackLabel}</p>
              ) : (
                <div className="space-y-4">
                  {risks.map((risk, index) => (
                    <div key={`${risk.description ?? `risk-${index}`}-${index}`} className="rounded-lg border border-muted/60">
                      <div className="px-4 py-3 bg-muted/50 flex items-center justify-between">
                        <p className="text-sm font-medium text-foreground">{risk.description ?? `Riesgo ${index + 1}`}</p>
                        <div className="flex gap-2">
                          {risk.impact && <Badge variant="outline">Impacto: {risk.impact}</Badge>}
                          {risk.probability && <Badge variant="outline">Prob: {risk.probability}</Badge>}
                        </div>
                      </div>
                      {(risk.mitigation || risk.impact || risk.probability) && (
                        <div className="px-4 py-3 space-y-2">
                          {risk.mitigation && (
                            <p className="text-xs text-muted-foreground">
                              <span className="font-semibold text-foreground">Mitigación:</span> {risk.mitigation}
                            </p>
                          )}
                          {risk.impact && (
                            <p className="text-xs text-muted-foreground">
                              <span className="font-semibold text-foreground">Impacto:</span> {risk.impact}
                            </p>
                          )}
                          {risk.probability && (
                            <p className="text-xs text-muted-foreground">
                              <span className="font-semibold text-foreground">Probabilidad:</span> {risk.probability}
                            </p>
                          )}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card className="border-muted bg-card/80">
              <CardHeader className="flex items-center gap-2">
                <HelpCircle className="w-5 h-5 text-primary" />
                <div>
                  <CardTitle>Preguntas abiertas</CardTitle>
                  <CardDescription>Responde estas preguntas para avanzar con definición y backlog.</CardDescription>
                </div>
              </CardHeader>
              <CardContent className="space-y-3">
                {openQuestions.length === 0 ? (
                  <p className="text-sm text-muted-foreground">{fallbackLabel}</p>
                ) : (
                  openQuestions.map((question, index) => (
                    <div key={`${question}-${index}`} className="flex items-start gap-3 text-sm text-muted-foreground">
                      <span className="mt-1 text-xs font-semibold text-primary">{index + 1}.</span>
                      <p>{question}</p>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>

            <Card className="border-muted bg-card/80">
              <CardHeader className="flex items-center gap-2">
                <FileQuestion className="w-5 h-5 text-muted-foreground" />
                <div>
                  <CardTitle>Último resumen del PM</CardTitle>
                  <CardDescription>Razón proporcionada por el agente para la última actualización.</CardDescription>
                </div>
              </CardHeader>
              <CardContent>
                {backlog.update_reason ? (
                  <p className="text-sm text-muted-foreground leading-relaxed">{backlog.update_reason}</p>
                ) : (
                  <p className="text-sm text-muted-foreground">{fallbackLabel}</p>
                )}
              </CardContent>
            </Card>
          </div>

          {!hasAnyContext && (
            <Card className="border-dashed border-muted">
              <CardContent className="py-8 text-center space-y-2">
                <p className="text-lg font-semibold text-foreground">Esperando contexto inicial</p>
                <p className="text-sm text-muted-foreground max-w-xl mx-auto">
                  Todavía no hay información de negocio disponible. Describe objetivos, usuarios y restricciones para que el PM
                  comience a estructurar el contexto del proyecto y luego habilite el backlog.
                </p>
              </CardContent>
            </Card>
          )}
        </div>
      </ScrollArea>
    </div>
  );
}

interface ContextListCardProps {
  title: string;
  icon: LucideIcon;
  items: string[];
  emptyLabel: string;
}

function ContextListCard({ title, icon: Icon, items, emptyLabel }: ContextListCardProps) {
  return (
    <Card className="border-muted bg-card/80">
      <CardHeader className="flex flex-row items-center gap-2">
        <Icon className="w-5 h-5 text-muted-foreground" />
        <div>
          <CardTitle className="text-base">{title}</CardTitle>
          <CardDescription>{items.length > 0 ? `${items.length} elementos` : 'Pendiente de definir'}</CardDescription>
        </div>
      </CardHeader>
      <CardContent>
        {items.length === 0 ? (
          <p className="text-sm text-muted-foreground">{emptyLabel}</p>
        ) : (
          <ul className="space-y-2 text-sm text-muted-foreground">
            {items.map((item, index) => (
              <li key={`${item}-${index}`} className="flex items-start gap-2">
                <ListChecks className="w-4 h-4 text-muted-foreground shrink-0 mt-0.5" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
