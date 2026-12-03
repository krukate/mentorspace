import { Avatar, type AvatarProps } from '@mui/material';
import { useSyncExternalStore } from 'react';

const versions = new Map<number, number>();
const listeners = new Set<() => void>();
function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}

export function refreshAvatar(id: number) {
  versions.set(id, Date.now());
  listeners.forEach(listener => listener());
}

export function EmployeeAvatar({ employeeId, ...props }: AvatarProps & { employeeId?: number | null }) {
  const version = useSyncExternalStore(subscribe, () => versions.get(employeeId ?? 0) ?? 0);
  return <Avatar {...props} src={employeeId ? `/api/v1/employees/${employeeId}/avatar/?v=${version}` : undefined}/>;
}
