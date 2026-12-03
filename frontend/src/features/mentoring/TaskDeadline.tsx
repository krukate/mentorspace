import { useState } from 'react';
import { Alert, Button, Stack, TextField, Typography } from '@mui/material';
import { apiFetch } from '../../api/client';

export function TaskDeadline({ taskId, deadline, onSaved }: {
  taskId: number; deadline: string | null; onSaved: () => Promise<void>;
}) {
  const [value, setValue] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  return <Stack component="form" spacing={1} onSubmit={async event => {
    event.preventDefault();
    setBusy(true);
    setError(false);
    try {
      await apiFetch(`/api/v1/mentoring/tasks/${taskId}/deadline/`, {
        method: 'PATCH', body: JSON.stringify({ due_at: value ? new Date(value).toISOString() : null }),
      });
      setValue('');
      await onSaved();
    } catch {
      setError(true);
    } finally {
      setBusy(false);
    }
  }}>
    <Typography>Срок сдачи: {deadline ? new Date(deadline).toLocaleString('ru-RU') : 'не указан'}</Typography>
    <TextField type="datetime-local" label="Новый срок сдачи" slotProps={{ inputLabel: { shrink: true } }}
      value={value} onChange={event => setValue(event.target.value)} disabled={busy} />
    {error && <Alert severity="error">Не удалось изменить срок.</Alert>}
    <Button type="submit" disabled={busy || (!deadline && !value)}>{value ? 'Изменить срок' : 'Удалить срок'}</Button>
  </Stack>;
}
