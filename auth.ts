import { apiFetch } from './client';

export const ROLES = ['employee', 'mentor', 'manager', 'hr', 'admin'] as const;
export type Role = (typeof ROLES)[number];
export type UserInfo = { id: number; email: string; employee_id: number | null; roles: Role[]; available_actions: string[]; must_change_password: boolean };
export type EmployeeInfo = { id: number; full_name: string; department: number | null; position: number | null; manager: number | null };

export const csrf = () => apiFetch<{ detail: string }>('/api/v1/auth/csrf/');
export const me = () => apiFetch<UserInfo>('/api/v1/auth/me/');
export const signIn = (email: string, password: string) => apiFetch<UserInfo>('/api/v1/auth/login/', { method: 'POST', body: JSON.stringify({ email, password }) });
export const signOut = () => apiFetch<void>('/api/v1/auth/logout/', { method: 'POST' });
export const changePassword = (current_password: string | undefined, new_password: string) => apiFetch<{ detail: string }>('/api/v1/auth/change-password/', { method: 'POST', body: JSON.stringify({ current_password, new_password }) });
export const employee = (id: number) => apiFetch<EmployeeInfo>(`/api/v1/employees/${id}/`);
