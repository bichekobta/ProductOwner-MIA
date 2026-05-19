'use client';

import { Link2, Plus, Trash2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Separator } from '@/components/ui/separator';
import { ProjectLink, formatDate } from './types';

interface BrainLinksTabProps {
  links: ProjectLink[];
  newLinkUrl: string;
  newLinkTitle: string;
  onUrlChange: (url: string) => void;
  onTitleChange: (title: string) => void;
  onAddLink: () => void;
  onRemoveLink: (linkId: string) => void;
}

export default function BrainLinksTab({
  links,
  newLinkUrl,
  newLinkTitle,
  onUrlChange,
  onTitleChange,
  onAddLink,
  onRemoveLink
}: BrainLinksTabProps) {
  return (
    <>
      <div className="px-6 py-4 space-y-3">
        <p className="text-sm text-muted-foreground">
          Guarda URLs importantes como repos, wikis o documentación
        </p>
        <div className="space-y-2">
          <Input
            placeholder="Título del enlace (opcional)"
            value={newLinkTitle}
            onChange={(e) => onTitleChange(e.target.value)}
          />
          <div className="flex gap-2">
            <Input
              placeholder="https://..."
              value={newLinkUrl}
              onChange={(e) => onUrlChange(e.target.value)}
              onKeyPress={(e) => e.key === 'Enter' && onAddLink()}
            />
            <Button onClick={onAddLink} size="icon">
              <Plus className="w-4 h-4" />
            </Button>
          </div>
        </div>
      </div>

      <Separator />

      <ScrollArea className="flex-1 px-6">
        <div className="space-y-2 py-4">
          {links.length === 0 ? (
            <div className="text-center py-12 text-muted-foreground">
              <Link2 className="w-12 h-12 mx-auto mb-3 opacity-30" />
              <p className="text-sm">No hay enlaces guardados</p>
            </div>
          ) : (
            links.map(link => (
              <div
                key={link.id}
                className="flex items-center gap-3 p-3 rounded-lg border bg-card hover:bg-accent transition-colors"
              >
                <Link2 className="w-5 h-5 text-muted-foreground shrink-0" />
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-medium truncate">{link.title}</p>
                  <a
                    href={link.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-xs text-blue-600 hover:underline truncate block"
                  >
                    {link.url}
                  </a>
                  <p className="text-xs text-muted-foreground">
                    Agregado el {formatDate(link.addedAt)}
                  </p>
                </div>
                <Button
                  variant="ghost"
                  size="icon"
                  onClick={() => onRemoveLink(link.id)}
                  className="shrink-0"
                >
                  <Trash2 className="w-4 h-4 text-destructive" />
                </Button>
              </div>
            ))
          )}
        </div>
      </ScrollArea>
    </>
  );
}
