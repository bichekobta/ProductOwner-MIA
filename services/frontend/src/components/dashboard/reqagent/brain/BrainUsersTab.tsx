'use client';

import { Users, Edit2, Check, Trash2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Separator } from '@/components/ui/separator';
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar';
import { Badge } from '@/components/ui/badge';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { ProjectUser, AVAILABLE_ROLES, getInitials } from './types';
import AddUserModal from './AddUserModal';

interface BrainUsersTabProps {
  users: ProjectUser[];
  isAddModalOpen: boolean;
  onOpenAddModal: (open: boolean) => void;
  newUserName: string;
  newUserEmail: string;
  newUserRole: string;
  onNewUserNameChange: (name: string) => void;
  onNewUserEmailChange: (email: string) => void;
  onNewUserRoleChange: (role: string) => void;
  onAddUser: () => void;
  editingUserId: string | null;
  editUserRole: string;
  onStartEdit: (userId: string, currentRole: string) => void;
  onEditRoleChange: (role: string) => void;
  onSaveEdit: (userId: string) => void;
  onRemoveUser: (userId: string) => void;
}

export default function BrainUsersTab({
  users,
  isAddModalOpen,
  onOpenAddModal,
  newUserName,
  newUserEmail,
  newUserRole,
  onNewUserNameChange,
  onNewUserEmailChange,
  onNewUserRoleChange,
  onAddUser,
  editingUserId,
  editUserRole,
  onStartEdit,
  onEditRoleChange,
  onSaveEdit,
  onRemoveUser
}: BrainUsersTabProps) {
  return (
    <>
      <div className="px-6 py-4">
        <p className="text-sm text-muted-foreground mb-4">
          Gestiona el equipo de trabajo del proyecto
        </p>
        <AddUserModal
          isOpen={isAddModalOpen}
          onOpenChange={onOpenAddModal}
          newUserName={newUserName}
          newUserEmail={newUserEmail}
          newUserRole={newUserRole}
          onNameChange={onNewUserNameChange}
          onEmailChange={onNewUserEmailChange}
          onRoleChange={onNewUserRoleChange}
          onAddUser={onAddUser}
        />
      </div>

      <Separator />

      <ScrollArea className="flex-1 px-6">
        <div className="space-y-3 py-4">
          {users.length === 0 ? (
            <div className="text-center py-12 text-muted-foreground">
              <Users className="w-12 h-12 mx-auto mb-3 opacity-30" />
              <p className="text-sm">No hay usuarios asignados</p>
            </div>
          ) : (
            users.map(user => (
              <div
                key={user.id}
                className="flex items-center gap-3 p-3 rounded-lg border bg-card hover:bg-accent transition-colors"
              >
                <Avatar className="h-10 w-10 shrink-0">
                  <AvatarImage src={user.avatar} alt={user.name} />
                  <AvatarFallback className="bg-purple-500/20 text-purple-600 font-semibold">
                    {getInitials(user.name)}
                  </AvatarFallback>
                </Avatar>
                
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-medium truncate">{user.name}</p>
                  <p className="text-xs text-muted-foreground truncate">{user.email}</p>
                  
                  {editingUserId === user.id ? (
                    <div className="flex items-center gap-2 mt-1">
                      <Select value={editUserRole} onValueChange={onEditRoleChange}>
                        <SelectTrigger className="h-7 text-xs">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {AVAILABLE_ROLES.map(role => (
                            <SelectItem key={role} value={role}>
                              {role}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                      <Button 
                        size="icon" 
                        variant="ghost" 
                        className="h-7 w-7"
                        onClick={() => onSaveEdit(user.id)}
                      >
                        <Check className="w-3 h-3" />
                      </Button>
                    </div>
                  ) : (
                    <Badge variant="secondary" className="mt-1 text-xs">
                      {user.role}
                    </Badge>
                  )}
                </div>

                <div className="flex gap-1 shrink-0">
                  {editingUserId !== user.id && (
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-8 w-8"
                      onClick={() => onStartEdit(user.id, user.role)}
                    >
                      <Edit2 className="w-3.5 h-3.5 text-muted-foreground" />
                    </Button>
                  )}
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-8 w-8"
                    onClick={() => onRemoveUser(user.id)}
                  >
                    <Trash2 className="w-3.5 h-3.5 text-destructive" />
                  </Button>
                </div>
              </div>
            ))
          )}
        </div>
      </ScrollArea>
    </>
  );
}
