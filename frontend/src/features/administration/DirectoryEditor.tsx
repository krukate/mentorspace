import { useState } from 'react';
import { Alert, Button, MenuItem, Stack, TextField } from '@mui/material';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { apiFetch } from '../../api/client';

export type Department = { id: number; name: string; parent_id: number | null };
export type Position = { id: number; name: string; description: string | null };
export type Directory = { departments: Department[]; positions: Position[] };

export function DirectoryEditor({ kind, directory }: { kind: keyof Directory; directory: Directory }) {
  const [id, setId] = useState<number | ''>('');
  const [name, setName] = useState('');
  const [parent, setParent] = useState<number | ''>('');
  const [description, setDescription] = useState('');
  const client = useQueryClient();
  const department = kind === 'departments';
  const save = useMutation({
    mutationFn: () => apiFetch(`/api/v1/administration/${kind}/${id ? `${id}/` : ''}`, {
      method: id ? 'PATCH' : 'POST',
      body: JSON.stringify(department ? { name, parent: parent || null } : { name, description: description || null }),
    }),
    onSuccess: async () => {
      choose('');
      await client.invalidateQueries({ queryKey: ['staff-directory'] });
    },
  });
  function choose(value: number | '') {
    setId(value);
    const entry = directory[kind].find(item => item.id === value);
    setName(entry?.name ?? '');
    setParent(entry && 'parent_id' in entry ? entry.parent_id ?? '' : '');
    setDescription(entry && 'description' in entry ? entry.description ?? '' : '');
  }
  return <Stack component="form" spacing={2} onSubmit={event => { event.preventDefault(); save.mutate(); }}>
    <TextField select label={department ? 'Подразделение' : 'Должность'} value={id}
      onChange={event => { save.reset(); choose(event.target.value ? Number(event.target.value) : ''); }}>
      <MenuItem value="">Создать новую запись</MenuItem>
      {directory[kind].map(item => <MenuItem key={item.id} value={item.id}>{item.name}</MenuItem>)}
    </TextField>
    <TextField required label="Название" value={name} onChange={event => setName(event.target.value)} />
    {department ? <TextField select label="Вышестоящее подразделение" value={parent}
      onChange={event => setParent(event.target.value ? Number(event.target.value) : '')}>
      <MenuItem value="">Без вышестоящего подразделения</MenuItem>
      {directory.departments.filter(item => item.id !== id).map(item =>
        <MenuItem key={item.id} value={item.id}>{item.name}</MenuItem>)}
    </TextField> : <TextField multiline label="Описание" value={description} onChange={event => setDescription(event.target.value)} />}
    {save.isError && <Alert severity="error">Не удалось сохранить запись. Проверьте название и связи.</Alert>}
    {save.isSuccess && <Alert severity="success">Запись сохранена.</Alert>}
    <Button type="submit" variant="contained" disabled={save.isPending || !name.trim()} sx={{ alignSelf: 'start' }}>Сохранить</Button>
  </Stack>;
}
