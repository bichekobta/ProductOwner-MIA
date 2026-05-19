export interface ProjectFile {
  id: string;
  name: string;
  type: string;
  size: number;
  uploadedAt: string;
}

export interface ProjectLink {
  id: string;
  url: string;
  title: string;
  addedAt: string;
}

export interface ProjectUser {
  id: string;
  name: string;
  email: string;
  avatar?: string;
  role: string;
  assignedAt: string;
}

export const AVAILABLE_ROLES = [
  'Developer',
  'QA Engineer',
  'Scrum Master',
  'Product Owner',
  'Designer',
  'DevOps',
  'Tech Lead',
  'Backend Developer',
  'Frontend Developer',
] as const;

// Utilidades compartidas
export const formatFileSize = (bytes: number): string => {
  if (bytes === 0) return '0 Bytes';
  const k = 1024;
  const sizes = ['Bytes', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
};

export const formatDate = (dateString: string): string => {
  return new Date(dateString).toLocaleDateString('es-ES', {
    day: '2-digit',
    month: 'short',
    year: 'numeric'
  });
};

export const getInitials = (name: string): string => {
  return name
    .split(' ')
    .map(word => word[0])
    .join('')
    .toUpperCase()
    .slice(0, 2);
};
