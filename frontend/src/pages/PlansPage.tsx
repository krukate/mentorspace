import { Link, useSearchParams } from 'react-router-dom';
import {
  Alert, Button, Card, FormControlLabel, Checkbox, LinearProgress, MenuItem, Pagination, Skeleton, Stack,
  Table, TableBody, TableCell, TableContainer, TableHead, TableRow, TextField, Typography,
} from '@mui/material';
import { useQuery } from '@tanstack/react-query';
import { apiFetch } from '../api/client';
import { useAuth } from '../app/auth';
import { type Plan, type Page, planStatus, errorMessage } from '../features/idp/types';
import { PageHeading, StatusBadge } from '../components/ui';

export function PlansPage() {
  const { user, hasRole } = useAuth();
  const [params, setParams] = useSearchParams();
  const manager = hasRole('manager');
  const staff = hasRole('hr', 'admin');
  const defaultScope = staff || hasRole('mentor') ? 'all' : manager ? 'reports' : 'mine';
  const scope = params.get('scope') ?? defaultScope;
  const status = params.get('status') ?? '';
  const archived = params.get('archived') === 'true';
  const overdue = params.get('overdue') === 'true';
  const search = params.get('search') ?? '';
  const page = Math.max(Number(params.get('page')) || 1, 1);
  const query = new URLSearchParams({ scope, status, archived: String(archived), overdue: String(overdue), search, page: String(page) });
  const plans = useQuery({
    queryKey: ['plans', user?.id, query.toString()],
    queryFn: () => apiFetch<Page<Plan & { employee_name: string }>>(`/api/v1/plans/?${query}`),
  });
  function filter(changes: Record<string, string>) {
    const next = new URLSearchParams(params);
    next.delete('page');
    for (const [key, value] of Object.entries(changes)) next.set(key, value);
    setParams(next);
  }
  return <Stack spacing={3}>
    <PageHeading title="ИПР"
      action={hasRole('mentor','hr','admin') && <Button component={Link} to="/mentoring/pairs">К наставническим парам</Button>} />
    <Stack component="form" direction={{ xs: 'column', md: 'row' }} flexWrap="wrap" gap={1.5}
      onSubmit={event => {
        event.preventDefault();
        filter({ search: String(new FormData(event.currentTarget).get('search') ?? '').trim() });
      }}>
      {(staff || manager) && <TextField select label="Планы" value={scope} size="small" sx={{ minWidth: 165 }}
        onChange={event => filter({ scope: event.target.value, status: '' })}>
        <MenuItem value="mine">Мои ИПР</MenuItem>
        {manager && <MenuItem value="reports">Подчинённые</MenuItem>}
        <MenuItem value="all">Все доступные</MenuItem>
      </TextField>}
      <TextField select label="Статус" size="small" value={status} sx={{ minWidth: 170 }}
        onChange={event => filter({ status: event.target.value })}>
        <MenuItem value="">Все статусы</MenuItem>
        {Object.entries(planStatus).map(([key, label]) => <MenuItem value={key} key={key}>{label}</MenuItem>)}
      </TextField>
      <TextField key={search} name="search" label="Поиск по сотруднику или цели" size="small" defaultValue={search} />
      <Button type="submit">Найти</Button>
      <FormControlLabel label="С просрочками" control={<Checkbox checked={overdue} onChange={(_, checked) => filter({ overdue: String(checked) })} />} />
      <Button onClick={() => filter({ archived: String(!archived), status: '' })}>{archived ? 'Текущие ИПР' : 'Архив'}</Button>
    </Stack>
    {plans.isError && <Alert severity="error" action={<Button onClick={() => void plans.refetch()}>Повторить</Button>}>{errorMessage(plans.error)}</Alert>}
    {plans.isPending && <Skeleton variant="rounded" height={220} />}
    {plans.data?.results.length ? <Card><TableContainer><Table>
      <TableHead><TableRow>
        <TableCell>Сотрудник</TableCell><TableCell>Период</TableCell><TableCell>Статус</TableCell>
        <TableCell>Прогресс</TableCell><TableCell>Просрочено</TableCell><TableCell />
      </TableRow></TableHead>
      <TableBody>{plans.data.results.map(plan => <TableRow key={plan.id} hover>
        <TableCell>{plan.employee_name}</TableCell><TableCell>{plan.period_start} — {plan.period_end}</TableCell>
        <TableCell><StatusBadge status={plan.status} /></TableCell>
        <TableCell sx={{ minWidth: 115 }}><Typography variant="caption">{plan.progress}%</Typography>
          <LinearProgress variant="determinate" value={plan.progress} /></TableCell>
        <TableCell>{plan.overdue_count || '—'}</TableCell>
        <TableCell><Button component={Link} to={`/plans/${plan.id}`}>Открыть</Button></TableCell>
      </TableRow>)}</TableBody>
    </Table></TableContainer></Card> : plans.isSuccess && <Typography color="text.secondary">Планы не найдены.</Typography>}
    {plans.data && plans.data.count > 15 && <Pagination page={page} count={Math.ceil(plans.data.count / 15)}
      onChange={(_, value) => filter({ page: String(value) })} />}
  </Stack>;
}
