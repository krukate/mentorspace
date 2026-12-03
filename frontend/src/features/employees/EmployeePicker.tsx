import { useState } from 'react';
import { Autocomplete, TextField } from '@mui/material';
import { useQuery } from '@tanstack/react-query';
import { apiFetch } from '../../api/client';
import { useAuth } from '../../app/auth';

type EmployeeOption = { id: number; full_name: string };

export function EmployeePicker({ label, value, onChange, helperText, scope }: {
  label: string; value: string; onChange: (value: string) => void; helperText?: string; scope?: 'assessments';
}) {
  const { user } = useAuth();
  const [search, setSearch] = useState('');
  const [previous, setPrevious] = useState<EmployeeOption | null>(null);
  const query = new URLSearchParams({ search });
  if (scope) query.set('scope', scope);
  const options = useQuery({
    queryKey: ['employee-picker', user?.id, scope, search],
    queryFn: () => apiFetch<EmployeeOption[]>(`/api/v1/employees/search/?${query}`),
  });
  const selected = options.data?.find(option => String(option.id) === value)
    ?? (previous && String(previous.id) === value ? previous : null);

  return <Autocomplete options={options.data ?? []} value={selected} filterOptions={items => items}
    getOptionLabel={option => option.full_name} isOptionEqualToValue={(option, active) => option.id === active.id}
    loading={options.isFetching} loadingText="Загрузка…" noOptionsText="Сотрудники не найдены"
    onInputChange={(_, text, reason) => { if (reason === 'input' || reason === 'clear') setSearch(text); }}
    onChange={(_, employee) => { setPrevious(employee); onChange(employee ? String(employee.id) : ''); }}
    renderInput={params => <TextField {...params} label={label} error={options.isError}
      helperText={options.isError ? 'Не удалось загрузить сотрудников.' : helperText} />} />;
}
