import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Alert, Button, Card, CardContent, CircularProgress, FormControlLabel, Checkbox, Pagination, Stack, Typography } from '@mui/material';
import { apiFetch } from '../api/client';
import { useAuth } from '../app/auth';

type Notice = { id: number; title: string; path: string; created_at: string; read_at: string | null };

export function NotificationsPage() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const [page, setPage] = useState(1);
  const [unread, setUnread] = useState(false);
  const client = useQueryClient();
  const key = ['notifications', user?.id];
  const list = useQuery({
    queryKey: [...key, page, unread],
    queryFn: () => apiFetch<{ count: number; results: Notice[] }>(`/api/v1/notifications/?page=${page}${unread ? '&unread=true' : ''}`),
  });
  const read = useMutation({
    mutationFn: (id: number | null) => apiFetch(id === null ? '/api/v1/notifications/read-all/' : `/api/v1/notifications/${id}/read/`, { method: 'POST' }),
    onSuccess: () => {
      setPage(1);
      return client.invalidateQueries({ queryKey: key });
    },
  });

  return <Stack spacing={2}>
    <Typography variant="h4" component="h1">Уведомления</Typography>
    <Stack direction="row" flexWrap="wrap" gap={1} justifyContent="space-between">
      <FormControlLabel label="Только непрочитанные" control={<Checkbox checked={unread} onChange={event => {
        setPage(1);
        setUnread(event.target.checked);
      }}/>} />
      <Button onClick={() => read.mutate(null)} disabled={read.isPending || !list.data?.count}>Прочитать все</Button>
    </Stack>
    {list.isPending && <CircularProgress aria-label="Загрузка уведомлений" />}
    {list.isError && <Alert severity="error" action={<Button onClick={() => { setPage(1); void list.refetch(); }}>Повторить</Button>}>Не удалось загрузить уведомления.</Alert>}
    {read.isError && <Alert severity="error">Не удалось отметить уведомление прочитанным.</Alert>}
    {list.isSuccess && list.data.count === 0 && <Typography color="text.secondary">Уведомлений пока нет.</Typography>}
    {list.data?.results.map(notice => <Card key={notice.id} variant="outlined"><CardContent>
      <Stack gap={1}>
        <Typography fontWeight={notice.read_at ? 400 : 700}>{notice.title}</Typography>
        <Typography variant="caption" color="text.secondary">{new Date(notice.created_at).toLocaleString('ru-RU')}</Typography>
        <Stack direction="row" flexWrap="wrap" gap={1}>
          <Button disabled={read.isPending} onClick={() => {
            if (notice.read_at) navigate(notice.path);
            else read.mutate(notice.id, { onSuccess: () => navigate(notice.path) });
          }}>Перейти</Button>
          {!notice.read_at && <Button disabled={read.isPending} onClick={() => read.mutate(notice.id)}>Прочитано</Button>}
        </Stack>
      </Stack>
    </CardContent></Card>)}
    {(list.data?.count ?? 0) > 25 && <Pagination page={page} count={Math.ceil((list.data?.count ?? 0) / 25)}
      onChange={(_, value) => setPage(value)} />}
  </Stack>;
}
