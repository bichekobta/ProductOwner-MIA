'use client';

import { Plus } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/dialog';
import { AVAILABLE_ROLES } from './types';

interface AddUserModalProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  newUserName: string;
  newUserEmail: string;
  newUserRole: string;
  onNameChange: (name: string) => void;
  onEmailChange: (email: string) => void;
  onRoleChange: (role: string) => void;
  onAddUser: () => void;
}

export default function AddUserModal({
  isOpen,
  onOpenChange,
  newUserName,
  newUserEmail,
  newUserRole,
  onNameChange,
  onEmailChange,
  onRoleChange,
  onAddUser
}: AddUserModalProps) {
  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DialogTrigger asChild>
        <Button variant="outline" className="w-full">
          <Plus className="w-4 h-4 mr-2" />
          Agregar Usuario
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Agregar Usuario al Proyecto</DialogTitle>
          <DialogDescription>
            Asigna un miembro del equipo a este proyecto
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-4 py-4">
          <div className="space-y-2">
            <Label htmlFor="user-name">Nombre Completo</Label>
            <Input
              id="user-name"
              placeholder="Juan Pérez"
              value={newUserName}
              onChange={(e) => onNameChange(e.target.value)}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="user-email">Email</Label>
            <Input
              id="user-email"
              type="email"
              placeholder="juan@example.com"
              value={newUserEmail}
              onChange={(e) => onEmailChange(e.target.value)}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="user-role">Rol</Label>
            <Select value={newUserRole} onValueChange={onRoleChange}>
              <SelectTrigger>
                <SelectValue placeholder="Selecciona un rol" />
              </SelectTrigger>
              <SelectContent>
                {AVAILABLE_ROLES.map(role => (
                  <SelectItem key={role} value={role}>
                    {role}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Cancelar
          </Button>
          <Button onClick={onAddUser}>Agregar</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
