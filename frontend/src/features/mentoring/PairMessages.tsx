import { EmployeeAvatar } from '../../components/EmployeeAvatar';
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react';
import { Alert, Box, Button, Card, CardContent, CircularProgress, Stack, TextField, Typography } from '@mui/material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError, apiFetch } from '../../api/client';

type Message = { id: number; sender: number; text: string; created_at: string; read_at: string | null };
type History = { next: string | null; results: Message[] };

import { useReadMessages } from './useReadMessages';

export function PairMessages({ pairId, employeeId, active }: { pairId: number; employeeId: number; active: boolean }) {
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const [draft, setDraft] = useState('');
  const [cursor, setCursor] = useState('');
  const historyRef = useRef<HTMLUListElement>(null);
  const previousLatestId = useRef<number | null>(null);
  const client = useQueryClient();
  const key = ['pair-messages', pairId, employeeId];
  const path = `/api/v1/mentoring/pairs/${pairId}/messages/` as const;
  const history = useQuery({
    queryKey: [...key, cursor],
    queryFn: () => apiFetch<History>(cursor ? `${path}?cursor=${encodeURIComponent(cursor)}` : path),
    refetchInterval: cursor ? false : 15000,
  });
  const unread = useQuery({
    queryKey: [...key, 'unread'],
    queryFn: () => apiFetch<{ count: number }>(`${path}unread/`),
    refetchInterval: 15000,
  });
  const send = useMutation({
    mutationFn: (text: string) => apiFetch<Message>(path, { method: 'POST', body: JSON.stringify({ text }) }),
    onSuccess: async () => {
      setDraft('');
      setCursor('');
      await client.invalidateQueries({ queryKey: key });
    },
  });
  const messages = history.data?.results ?? [];
  const latestId = messages[0]?.id ?? null;
  useEffect(() => {
    if (cursor || latestId === null) return;
    historyRef.current?.scrollTo({ top: historyRef.current.scrollHeight, behavior: previousLatestId.current ? 'smooth' : 'auto' });
    previousLatestId.current = latestId;
  }, [cursor, latestId]);
  const unreadIds = messages.filter(message => message.sender !== employeeId && !message.read_at).map(message => message.id);
  useReadMessages(`${path}read/`, unreadIds, key);
  const next = history.data?.next;
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    inputRef.current?.focus();
    if (draft.trim() && !send.isPending) send.mutate(draft.trim());
  }
  function sendOnEnter(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key !== 'Enter' || event.nativeEvent.isComposing) return;
    event.preventDefault();
    if (event.ctrlKey) {
      const input = inputRef.current;
      if (!input || send.isPending || draft.length - (input.selectionEnd - input.selectionStart) >= 4000) return;
      input.setRangeText('\n', input.selectionStart, input.selectionEnd, 'end');
      setDraft(input.value);
      return;
    }
    inputRef.current?.focus();
    if (draft.trim() && !send.isPending) send.mutate(draft.trim());
  }

  return (
    <Card>
      <CardContent>
        <Stack spacing={2}>
          <Typography variant="h6" component="h2">Сообщения{unread.data?.count ? ` · непрочитанных: ${unread.data.count}` : ''}</Typography>
          {(history.isError || unread.isError) && (
            <Alert severity="error" action={<Button onClick={() => void client.invalidateQueries({ queryKey: key })}>Повторить</Button>}>
              Не удалось загрузить переписку.
            </Alert>
          )}
          {history.isPending && <CircularProgress size={24} aria-label="Загрузка сообщений" />}
          {history.isSuccess && !messages.length && <Typography color="text.secondary">Сообщений пока нет.</Typography>}
          {(next || cursor) && <Stack direction="row" gap={1} flexWrap="wrap">
            {next && <Button onClick={() => setCursor(new URL(next).searchParams.get('cursor') ?? '')}>Более ранние</Button>}
            {cursor && <Button onClick={() => setCursor('')}>К последним</Button>}
          </Stack>}
          <Stack ref={historyRef} component="ul" spacing={1} aria-label="История переписки"
            sx={{ listStyle: 'none', m: 0, p: 0, maxHeight: 480, overflowY: 'auto' }}>
            {[...messages].reverse().map(message => {
              const own = message.sender === employeeId;
              return (
                <Box component="li" key={message.id} sx={{
                  alignSelf: own ? 'flex-end' : 'flex-start', maxWidth: '90%', p: 1.5,
                  border: 1, borderColor: own ? 'primary.main' : 'divider', borderRadius: 2,
                }}>
                  <EmployeeAvatar employeeId={message.sender} sx={{width:26,height:26,fontSize:12}}/>
                  <Typography variant="caption" color="text.secondary" component="div">
                    {own ? 'Вы' : 'Собеседник'} · {new Date(message.created_at).toLocaleString('ru-RU')}
                    {own && message.read_at && ' · прочитано'}
                  </Typography>
                  <Typography sx={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{message.text}</Typography>
                </Box>
              );
            })}
          </Stack>
          {active && (
            <Stack component="form" onSubmit={submit} spacing={1}>
              <TextField inputRef={inputRef} value={draft} onChange={event => setDraft(event.target.value)} onKeyDown={sendOnEnter} label="Сообщение"
                multiline minRows={2} maxRows={8} slotProps={{ htmlInput: { maxLength: 4000, readOnly: send.isPending } }} />
              {send.isError && <Alert severity="error">
                {send.error instanceof ApiError && send.error.status === 429
                  ? 'Слишком много сообщений. Попробуйте через минуту.'
                  : 'Не удалось отправить сообщение.'}
              </Alert>}
              <Button type="submit" variant="contained" disabled={!draft.trim() || send.isPending} sx={{ alignSelf: 'flex-start' }}>
                Отправить
              </Button>
            </Stack>
          )}
        </Stack>
      </CardContent>
    </Card>
  );
}
