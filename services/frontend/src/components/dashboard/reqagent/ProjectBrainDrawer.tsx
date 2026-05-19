'use client';

import { useState } from 'react';
import { Brain, FileText, Link2, FileCode, Users } from 'lucide-react';
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';

// Componentes modulares
import BrainFilesTab from './brain/BrainFilesTab';
import BrainLinksTab from './brain/BrainLinksTab';
import BrainRulesTab from './brain/BrainRulesTab';
import BrainUsersTab from './brain/BrainUsersTab';

// Tipos
import { ProjectFile, ProjectLink, ProjectUser } from './brain/types';

interface ProjectBrainDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  projectId: string;
  projectName?: string;
}

export default function ProjectBrainDrawer({
  isOpen,
  onClose,
  projectId,
  projectName = 'Proyecto'
}: ProjectBrainDrawerProps) {
  // Estados para Archivos
  const [files, setFiles] = useState<ProjectFile[]>([]);

  // Estados para Enlaces
  const [links, setLinks] = useState<ProjectLink[]>([]);
  const [newLinkUrl, setNewLinkUrl] = useState('');
  const [newLinkTitle, setNewLinkTitle] = useState('');

  // Estados para Reglas
  const [globalRules, setGlobalRules] = useState('');

  // Estados para Usuarios
  const [users, setUsers] = useState<ProjectUser[]>([
    {
      id: '1',
      name: 'Juan Pérez',
      email: 'juan.perez@example.com',
      avatar: undefined,
      role: 'Developer',
      assignedAt: new Date().toISOString()
    },
    {
      id: '2',
      name: 'María González',
      email: 'maria.gonzalez@example.com',
      avatar: undefined,
      role: 'QA Engineer',
      assignedAt: new Date().toISOString()
    }
  ]);
  const [isAddUserModalOpen, setIsAddUserModalOpen] = useState(false);
  const [newUserName, setNewUserName] = useState('');
  const [newUserEmail, setNewUserEmail] = useState('');
  const [newUserRole, setNewUserRole] = useState('Developer');
  const [editingUserId, setEditingUserId] = useState<string | null>(null);
  const [editUserRole, setEditUserRole] = useState('');

  // ========== HANDLERS PARA ARCHIVOS ==========
  const handleFileUpload = (event: React.ChangeEvent<HTMLInputElement>) => {
    const uploadedFiles = Array.from(event.target.files || []);
    const newFiles: ProjectFile[] = uploadedFiles.map(file => ({
      id: crypto.randomUUID(),
      name: file.name,
      type: file.type,
      size: file.size,
      uploadedAt: new Date().toISOString()
    }));
    setFiles(prev => [...prev, ...newFiles]);
  };

  const handleRemoveFile = (fileId: string) => {
    setFiles(prev => prev.filter(f => f.id !== fileId));
  };

  // ========== HANDLERS PARA ENLACES ==========
  const handleAddLink = () => {
    if (!newLinkUrl.trim()) return;
    const newLink: ProjectLink = {
      id: crypto.randomUUID(),
      url: newLinkUrl,
      title: newLinkTitle || new URL(newLinkUrl).hostname,
      addedAt: new Date().toISOString()
    };
    setLinks(prev => [...prev, newLink]);
    setNewLinkUrl('');
    setNewLinkTitle('');
  };

  const handleRemoveLink = (linkId: string) => {
    setLinks(prev => prev.filter(l => l.id !== linkId));
  };

  // ========== HANDLERS PARA REGLAS ==========
  const handleSaveRules = () => {
    // TODO: Implementar guardado en backend
    console.log('Guardando reglas:', globalRules);
  };

  // ========== HANDLERS PARA USUARIOS ==========
  const handleAddUser = () => {
    if (!newUserName.trim() || !newUserEmail.trim()) return;
    
    const newUser: ProjectUser = {
      id: crypto.randomUUID(),
      name: newUserName,
      email: newUserEmail,
      role: newUserRole,
      assignedAt: new Date().toISOString()
    };
    
    setUsers(prev => [...prev, newUser]);
    setNewUserName('');
    setNewUserEmail('');
    setNewUserRole('Developer');
    setIsAddUserModalOpen(false);
  };

  const handleStartEditUser = (userId: string, currentRole: string) => {
    setEditingUserId(userId);
    setEditUserRole(currentRole);
  };

  const handleSaveEditUser = (userId: string) => {
    setUsers(prev => prev.map(user => 
      user.id === userId 
        ? { ...user, role: editUserRole }
        : user
    ));
    setEditingUserId(null);
    setEditUserRole('');
  };

  const handleRemoveUser = (userId: string) => {
    setUsers(prev => prev.filter(u => u.id !== userId));
  };

  return (
    <Sheet open={isOpen} onOpenChange={onClose}>
      <SheetContent side="right" className="w-[600px] sm:max-w-[600px] p-0 flex flex-col">
        {/* Header */}
        <SheetHeader className="px-6 py-4 border-b">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-lg bg-purple-500/20 flex items-center justify-center">
              <Brain className="w-5 h-5 text-purple-600" />
            </div>
            <div className="flex-1">
              <SheetTitle className="text-xl">Cerebro del Proyecto</SheetTitle>
              <SheetDescription className="text-sm">
                {projectName}
              </SheetDescription>
            </div>
          </div>
        </SheetHeader>

        {/* Tabs */}
        <Tabs defaultValue="files" className="flex-1 flex flex-col overflow-hidden">
          <TabsList className="mx-6 mt-4 grid w-full grid-cols-4 gap-1">
            <TabsTrigger value="files" className="text-xs px-2">
              <FileText className="w-3.5 h-3.5 mr-1.5" />
              Docs
            </TabsTrigger>
            <TabsTrigger value="links" className="text-xs px-2">
              <Link2 className="w-3.5 h-3.5 mr-1.5" />
              Links
            </TabsTrigger>
            <TabsTrigger value="rules" className="text-xs px-2">
              <FileCode className="w-3.5 h-3.5 mr-1.5" />
              Rules
            </TabsTrigger>
            <TabsTrigger value="users" className="text-xs px-2">
              <Users className="w-3.5 h-3.5 mr-1.5" />
              Users
            </TabsTrigger>
          </TabsList>

          {/* Tab: Archivos */}
          <TabsContent value="files" className="flex-1 flex flex-col mt-0 overflow-hidden">
            <BrainFilesTab
              files={files}
              onFileUpload={handleFileUpload}
              onRemoveFile={handleRemoveFile}
            />
          </TabsContent>

          {/* Tab: Enlaces */}
          <TabsContent value="links" className="flex-1 flex flex-col mt-0 overflow-hidden">
            <BrainLinksTab
              links={links}
              newLinkUrl={newLinkUrl}
              newLinkTitle={newLinkTitle}
              onUrlChange={setNewLinkUrl}
              onTitleChange={setNewLinkTitle}
              onAddLink={handleAddLink}
              onRemoveLink={handleRemoveLink}
            />
          </TabsContent>

          {/* Tab: Reglas */}
          <TabsContent value="rules" className="flex-1 flex flex-col mt-0 overflow-hidden">
            <BrainRulesTab
              globalRules={globalRules}
              onRulesChange={setGlobalRules}
              onSaveRules={handleSaveRules}
            />
          </TabsContent>

          {/* Tab: Usuarios */}
          <TabsContent value="users" className="flex-1 flex flex-col mt-0 overflow-hidden">
            <BrainUsersTab
              users={users}
              isAddModalOpen={isAddUserModalOpen}
              onOpenAddModal={setIsAddUserModalOpen}
              newUserName={newUserName}
              newUserEmail={newUserEmail}
              newUserRole={newUserRole}
              onNewUserNameChange={setNewUserName}
              onNewUserEmailChange={setNewUserEmail}
              onNewUserRoleChange={setNewUserRole}
              onAddUser={handleAddUser}
              editingUserId={editingUserId}
              editUserRole={editUserRole}
              onStartEdit={handleStartEditUser}
              onEditRoleChange={setEditUserRole}
              onSaveEdit={handleSaveEditUser}
              onRemoveUser={handleRemoveUser}
            />
          </TabsContent>
        </Tabs>
      </SheetContent>
    </Sheet>
  );
}
