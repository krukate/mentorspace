export type ApiErrorBody = { error?: { code?: string; details?: unknown } };

export class ApiError extends Error {
  constructor(public readonly status: number, public readonly code: string, public readonly details: unknown) {
    super(`API error (${status}): ${code}`);
    this.name = 'ApiError';
  }
}

function cookie(name: string): string | undefined {
  const entry = document.cookie.split('; ').find((part) => part.startsWith(`${name}=`));
  return entry ? decodeURIComponent(entry.slice(name.length + 1)) : undefined;
}

export async function apiFetch<T>(path: `/api/${string}`, init: RequestInit = {}): Promise<T> {
  const method = (init.method ?? 'GET').toUpperCase();
  const headers = new Headers(init.headers);
  if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  if (!['GET', 'HEAD', 'OPTIONS', 'TRACE'].includes(method)) {
    const csrf = cookie('csrftoken');
    if (csrf) headers.set('X-CSRFToken', csrf);
  }
  let response: Response;
  try {
    response = await fetch(path, { ...init, headers, credentials: 'include' });
  } catch {
    throw new ApiError(0, 'network_error', 'Не удалось подключиться к серверу');
  }
  const contentType = response.headers.get('content-type') ?? '';
  const payload: unknown = contentType.includes('application/json') ? await response.json() : await response.text();
  if (!response.ok) {
    const error = payload && typeof payload === 'object' ? (payload as ApiErrorBody).error : undefined;
    throw new ApiError(response.status, error?.code ?? 'http_error', error?.details ?? payload);
  }
  return payload as T;
}

export async function apiList<T>(path: `/api/${string}`): Promise<T[]> {
  const items: T[] = [];
  const visited = new Set<string>();
  let page: `/api/${string}` | null = path;
  while (page && !visited.has(page)) {
    visited.add(page);
    const result: T[] | { results: T[]; next: string | null } = await apiFetch(page);
    if (Array.isArray(result)) return [...items, ...result];
    items.push(...result.results);
    const next: URL | null = result.next ? new URL(result.next, window.location.origin) : null;
    page = next?.pathname.startsWith('/api/') ? `${next.pathname}${next.search}` as `/api/${string}` : null;
  }
  return items;
}
