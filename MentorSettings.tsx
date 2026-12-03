import { useState } from 'react';
import { Alert, Button, FormControlLabel, Stack, Switch, TextField } from '@mui/material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError, apiFetch } from '../../api/client';
import { useAuth } from '../../app/auth';
import { SectionCard } from '../../components/ui';
import { endpoint, send, type Profile } from './api';
import { useNotice } from './common';

export function MentorSettings() {
  const { user } = useAuth();
  const client = useQueryClient();
  const key = ['mentor-settings', user?.id];
  const profile = useQuery({
    queryKey: key,
    queryFn: async () => {
      try {
        return await apiFetch<Profile>(endpoint('my-profile/'));
      } catch (error) {
        if (error instanceof ApiError && error.status === 404) return null;
        throw error;
      }
    },
  });

  return <SectionCard title="Настройки наставника">
    {profile.isPending && <p>Загрузка…</p>}
    {profile.isError && <Alert severity="error" action={<Button onClick={() => void profile.refetch()}>Повторить</Button>}>
      Не удалось загрузить настройки наставника.
    </Alert>}
    {profile.isSuccess && <MentorSettingsForm profile={profile.data} onSaved={saved => client.setQueryData(key, saved)} />}
  </SectionCard>;
}

function MentorSettingsForm({ profile, onSaved }: { profile: Profile | null; onSaved: (saved: Profile) => void }) {
  const [capacity, setCapacity] = useState(String(profile?.capacity ?? 1));
  const [available, setAvailable] = useState(profile?.is_available ?? true);
  const { notice, fail, ok } = useNotice();
  const save = useMutation({
    mutationFn: () => send<Profile>('my-profile/', 'PATCH', { capacity: Number(capacity), is_available: available }),
    onSuccess: saved => {
      onSaved(saved);
      ok('Настройки сохранены.');
    },
    onError: fail,
  });
  const limit = Number(capacity);
  return <Stack component="form" spacing={2} onSubmit={event => { event.preventDefault(); save.mutate(); }}>
    {notice}
    <FormControlLabel control={<Switch checked={available} onChange={(_, checked) => setAvailable(checked)} />}
      label="Готов принимать подопечных" />
    <TextField label="Максимум подопечных" type="number" required value={capacity} onChange={event => setCapacity(event.target.value)}
      slotProps={{ htmlInput: { min: profile?.active_pairs ?? 0, max: 32767, step: 1 } }} />
    <Button type="submit" variant="contained" sx={{ alignSelf: 'start' }}
      disabled={save.isPending || !capacity || !Number.isInteger(limit) || limit < (profile?.active_pairs ?? 0) || limit > 32767}>
      {profile ? 'Сохранить' : 'Создать профиль наставника'}
    </Button>
  </Stack>;
}
