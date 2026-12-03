import { useState } from 'react';
import {
  Alert, CircularProgress, MenuItem, Pagination, Stack, Table, TableBody, TableCell,
  TableContainer, TableHead, TableRow, TextField, Typography,
} from '@mui/material';
import { useQuery } from '@tanstack/react-query';
import { apiFetch } from '../api/client';
import { useAuth } from '../app/auth';

type AuditEvent = {
  id: number; actor: number; action: string; entity_type: string; entity_id: number; occurred_at: string;
  metadata: { source_id?: number; from_status?: string; to_status?: string };
};

const objects: Record<string, string> = {
  program: 'Программа', pair: 'Пара', session: 'Встреча', task: 'Задание', stage: 'Этап пары',
  idp_plan: 'ИПР', idp_goal: 'Цель ИПР', idp_activity: 'Мероприятие ИПР', survey_assignment: 'Назначение анкеты',
  survey_access_grant: 'Доступ к анкете', employee: 'Сотрудник',
  department: 'Подразделение', position: 'Должность',
};
const actions: Record<string, string> = {
  program_created: 'Программа создана', program_updated: 'Программа изменена', program_start: 'Программа запущена',
  program_finish: 'Программа завершена', program_cancel: 'Программа отменена', pair_assigned: 'Пара назначена',
  pair_completed: 'Пара завершена', pair_mentor_replaced: 'Наставник заменён', stage_changed: 'Статус этапа изменён',
  session_scheduled: 'Встреча запланирована', session_rescheduled: 'Встреча изменена', session_cancel: 'Встреча отменена',
  session_hold: 'Встреча проведена', task_assigned: 'Задание назначено', task_due_changed: 'Срок задания изменён',
  task_submitted: 'Задание сдано', task_reviewed: 'Задание проверено', task_cancelled: 'Задание отменено',
  idp_created: 'ИПР создан', idp_updated: 'ИПР изменён', idp_status_changed: 'Статус ИПР изменён',
  idp_goal_evaluated: 'Цель оценена', idp_archived: 'ИПР архивирован', idp_goal_created: 'Цель создана',
  idp_goal_updated: 'Цель изменена', idp_goal_deleted: 'Цель удалена', idp_activity_created: 'Мероприятие создано',
  idp_activity_updated: 'Мероприятие изменено', idp_activity_deleted: 'Мероприятие удалено',
  idp_activity_progress: 'Ход мероприятия обновлён', survey_assigned: 'Анкета назначена',
  survey_cancelled: 'Назначение отменено', survey_access_granted: 'Доступ к анкете выдан',
  survey_access_revoked: 'Доступ к анкете отозван',
  employee_created: 'Сотрудник создан', employee_updated: 'Карточка изменена', employee_roles_changed: 'Роли изменены',
  employee_password_reset: 'Доступ сброшен', employee_reactivated: 'Доступ восстановлен', employee_deactivated: 'Доступ заблокирован',
  department_created: 'Подразделение создано', department_updated: 'Подразделение изменено',
  position_created: 'Должность создана', position_updated: 'Должность изменена',
};
const filters = { entity_type: '', action: '', start: '', end: '' };

export function AuditPage() {
  const { user, hasRole } = useAuth();
  const [values, setValues] = useState(filters);
  const [page, setPage] = useState(1);
  const permitted = hasRole('hr', 'admin');
  const invalidPeriod = Boolean(values.start && values.end && values.start > values.end);
  const query = new URLSearchParams(Object.entries(values).filter(([, value]) => value));
  query.set('page', String(page));
  const events = useQuery({
    queryKey: ['audit-events', user?.id, query.toString()],
    queryFn: () => apiFetch<{ count: number; results: AuditEvent[] }>(`/api/v1/audit/events/?${query}`),
    enabled: permitted && !invalidPeriod,
  });
  function change(field: keyof typeof filters, value: string) {
    setValues(previous => ({ ...previous, [field]: value }));
    setPage(1);
  }

  if (!permitted) return <Alert severity="warning">Журнал недоступен для вашей роли.</Alert>;
  return <Stack spacing={2}>
    <Typography variant="h4" component="h1">Журнал действий</Typography>
    <Stack direction={{xs: 'column', md: 'row'}} gap={2}>
      <TextField select fullWidth label="Объект" value={values.entity_type} onChange={event => change('entity_type', event.target.value)}>
        <MenuItem value="">Все объекты</MenuItem>
        {Object.entries(objects).map(([value, label]) => <MenuItem key={value} value={value}>{label}</MenuItem>)}
      </TextField>
      <TextField select fullWidth label="Действие" value={values.action} onChange={event => change('action', event.target.value)}>
        <MenuItem value="">Все действия</MenuItem>
        {Object.entries(actions).map(([value, label]) => <MenuItem key={value} value={value}>{label}</MenuItem>)}
      </TextField>
      <TextField type="date" label="С даты" value={values.start} onChange={event => change('start', event.target.value)}
        slotProps={{ inputLabel: { shrink: true } }} />
      <TextField type="date" label="По дату" value={values.end} onChange={event => change('end', event.target.value)}
        error={invalidPeriod} helperText={invalidPeriod ? 'Проверьте границы периода.' : undefined}
        slotProps={{ inputLabel: { shrink: true } }} />
    </Stack>
    {!invalidPeriod && events.isPending && <CircularProgress aria-label="Загрузка журнала" />}
    {events.isError && <Alert severity="error">Не удалось загрузить журнал.</Alert>}
    {events.data?.count === 0 && <Typography color="text.secondary">Нет событий по выбранным фильтрам.</Typography>}
    {Boolean(events.data?.count) && <TableContainer>
      <Table size="small" aria-label="События журнала">
        <TableHead><TableRow>
          <TableCell>Дата и время</TableCell><TableCell>Действие</TableCell><TableCell>Объект</TableCell>
          <TableCell>Учётная запись</TableCell><TableCell>Статус</TableCell>
        </TableRow></TableHead>
        <TableBody>{events.data?.results.map(event => <TableRow key={event.id}>
          <TableCell>{new Date(event.occurred_at).toLocaleString('ru-RU')}</TableCell>
          <TableCell>{actions[event.action] ?? event.action}</TableCell>
          <TableCell>{objects[event.entity_type] ?? event.entity_type} №{event.entity_id}</TableCell>
          <TableCell>№{event.actor}</TableCell>
          <TableCell>{[event.metadata.from_status, event.metadata.to_status].filter(Boolean).join(' → ') || '—'}</TableCell>
        </TableRow>)}</TableBody>
      </Table>
    </TableContainer>}
    {(events.data?.count ?? 0) > 25 && <Pagination page={page} count={Math.ceil((events.data?.count ?? 0) / 25)}
      onChange={(_, value) => setPage(value)} />}
  </Stack>;
}
