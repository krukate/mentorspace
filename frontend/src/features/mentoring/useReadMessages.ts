import { useEffect } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { apiFetch } from '../../api/client';

export function useReadMessages(path: `/api/${string}`, ids: number[], queryKey: readonly unknown[]) {
  const client = useQueryClient();
  const batch = JSON.stringify(ids.slice(0, 25));
  const key = JSON.stringify(queryKey);
  useEffect(() => {
    if (batch === '[]') return;
    let cancelled = false;
    let retry: ReturnType<typeof setTimeout>;
    const read = async () => {
      try {
        await apiFetch(path, {method:'POST', body: JSON.stringify({ids: JSON.parse(batch)})});
        await Promise.all([client.invalidateQueries({queryKey: JSON.parse(key)}), client.invalidateQueries({queryKey:['chats']})]);
      } catch {
        if (!cancelled) retry = setTimeout(read, 10000);
      }
    };
    void read();
    return () => { cancelled = true; clearTimeout(retry); };
  }, [batch, client, key, path]);
}
