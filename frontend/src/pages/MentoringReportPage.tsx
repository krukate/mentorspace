import { useState } from 'react';
import {
  Accordion, AccordionDetails, AccordionSummary, Alert, Box, Button, CircularProgress, LinearProgress, MenuItem,
  Pagination, Stack, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, TextField, Typography,
} from '@mui/material';
import { useQuery } from '@tanstack/react-query';
import { apiFetch } from '../api/client';
import { useAuth } from '../app/auth';
import { NavigationIcon } from '../components/NavigationIcon';
import { Status } from '../features/mentoring/common';

type Counts = Record<string, number> & { total: number };
type ReportRow = {
  id: number; title: string; status: string; start_date: string; end_date: string | null; responsible: string | null;
  participants: number; pairs: Counts; active_load: Record<string, number>; mean_pair_days: number | null;
  sessions: Counts; held_percent: number | null; tasks: Counts; surveys: Counts; plans: Counts; activities: Counts;
};
type Options = { programs: { id: number; title: string }[]; departments: { id: number; name: string }[] };

const filters = { program: '', department: '', status: '', start: '', end: '' };
const statuses = { draft: 'Черновик', active: 'Активна', completed: 'Завершена', cancelled: 'Отменена' };
const labels = {
  pairs: ['Пары', { active: 'Активные', completed: 'Завершённые', cancelled: 'Отменённые', mentors: 'Наставники' }],
  sessions: ['Встречи', { scheduled: 'Запланированы', held: 'Проведены', cancelled: 'Отменены' }],
  tasks: ['Задания', { assigned: 'Назначены', in_progress: 'В работе', review: 'На проверке', revision: 'На доработке',
    completed: 'Приняты', cancelled: 'Отменены', overdue: 'Просрочены' }],
  surveys: ['Назначения анкет', { pending: 'Ожидают', completed: 'Заполнены', cancelled: 'Отменены', overdue: 'Просрочены',
    baseline: 'Первичные', followup: 'Повторные' }],
  plans: ['ИПР', { draft: 'Черновики', pending_approval: 'На согласовании', revision: 'На пересмотре',
    active: 'Активные', completed: 'Завершённые' }],
  activities: ['Мероприятия ИПР', { planned: 'Запланированы', in_progress: 'В работе', completed: 'Завершены', cancelled: 'Отменены' }],
} as const;
const sections = Object.keys(labels) as Array<keyof typeof labels>;

export function MentoringReportPage() {
  const { user, hasRole } = useAuth();
  const [values, setValues] = useState(filters);
  const [page, setPage] = useState(1);
  const invalidPeriod = Boolean(values.start && values.end && values.start > values.end);
  const params = new URLSearchParams(Object.entries(values).filter(([, value]) => value));
  const query = params.toString();
  params.set('page', String(page));
  const allow = hasRole('mentor', 'hr', 'admin');
  const options = useQuery({
    queryKey: ['report-options', user?.id],
    queryFn: () => apiFetch<Options>('/api/v1/analytics/mentoring/options/'),
    enabled: allow,
  });
  const report = useQuery({
    queryKey: ['mentoring-report', user?.id, query, page],
    queryFn: () => apiFetch<{ count: number; results: ReportRow[] }>(`/api/v1/analytics/mentoring/?${params.toString()}`),
    enabled: allow && !invalidPeriod,
  });
  function change(field: keyof typeof filters, value: string) {
    setPage(1);
    setValues(previous => ({ ...previous, [field]: value }));
  }

  if (!allow) return <Alert severity="warning">Отчёт недоступен для вашей роли.</Alert>;

  return <Stack spacing={2.5}>
    <Typography variant="h4" component="h1">Отчёт по наставничеству</Typography>
    <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', sm: 'repeat(2, 1fr)', lg: 'repeat(3, 1fr)' } }}>
      <TextField select label="Программа" value={values.program} onChange={event => change('program', event.target.value)}>
        <MenuItem value="">Все программы</MenuItem>
        {options.data?.programs.map(program => <MenuItem key={program.id} value={String(program.id)}>{program.title}</MenuItem>)}
      </TextField>
      <TextField select label="Статус программы" value={values.status} onChange={event => change('status', event.target.value)}>
        <MenuItem value="">Все статусы</MenuItem>
        {Object.entries(statuses).map(([value, label]) => <MenuItem key={value} value={value}>{label}</MenuItem>)}
      </TextField>
      {hasRole('hr', 'admin') && <TextField select label="Подразделение" value={values.department}
        onChange={event => change('department', event.target.value)}>
        <MenuItem value="">Все подразделения</MenuItem>
        {options.data?.departments.map(department => <MenuItem key={department.id} value={String(department.id)}>{department.name}</MenuItem>)}
      </TextField>}
      <TextField type="date" label="Начало периода" value={values.start} onChange={event => change('start', event.target.value)}
        slotProps={{ inputLabel: { shrink: true } }} />
      <TextField type="date" label="Конец периода" value={values.end} onChange={event => change('end', event.target.value)}
        error={invalidPeriod} helperText={invalidPeriod ? 'Конец периода должен быть не раньше начала.' : undefined}
        slotProps={{ inputLabel: { shrink: true } }} />
      <Button component="a" href={invalidPeriod ? undefined : `/api/v1/analytics/mentoring/export/?${query}`}
        disabled={invalidPeriod} sx={{ alignSelf: 'start' }}>Скачать CSV</Button>
    </Box>
    {options.isError && <Alert severity="error">Не удалось загрузить справочники фильтров.</Alert>}
    {!invalidPeriod && report.isPending && <CircularProgress aria-label="Загрузка отчёта" />}
    {report.isError && <Alert severity="error" action={<Button onClick={() => void report.refetch()}>Повторить</Button>}>
      Не удалось загрузить отчёт.
    </Alert>}
    {report.data && <>
      <Typography>Программ по фильтрам: {report.data.count}</Typography>
      {!report.data.count && <Typography color="text.secondary">Нет данных за выбранный период.</Typography>}
      {report.data.results.map(row => <Accordion key={row.id}>
        <AccordionSummary expandIcon={<NavigationIcon name="chevron" />}>
          <Stack direction="row" spacing={2} alignItems="center" flexWrap="wrap">
            <Typography component="h2" fontWeight={700}>{row.title}</Typography><Status value={row.status} />
          </Stack>
        </AccordionSummary>
        <AccordionDetails>
          <Stack spacing={2}>
            <Typography>{row.start_date} — {row.end_date ?? 'срок не указан'} · Участники: {row.participants}
              {row.responsible && ` · Ответственный: ${row.responsible}`}</Typography>
            <Typography>Средняя длительность пары: {row.mean_pair_days === null ? 'нет данных' : `${row.mean_pair_days} дн.`}</Typography>
            <Typography>Активных пар на наставника: {Object.entries(row.active_load).map(([pairs, mentors]) =>
              `${pairs} пар — ${mentors} наставников`).join(', ') || 'нет данных'}</Typography>
            <Typography>Доля проведённых встреч: {row.held_percent === null ? 'нет данных' : `${row.held_percent}%`}</Typography>
            {row.held_percent !== null && <LinearProgress variant="determinate" value={row.held_percent} aria-label="Доля проведённых встреч" />}
            <TableContainer>
              <Table size="small" aria-label="Показатели программы">
                <TableHead><TableRow><TableCell>Раздел</TableCell><TableCell align="right">Всего</TableCell><TableCell>По статусам и типам</TableCell></TableRow></TableHead>
                <TableBody>{sections.map(section => <TableRow key={section}>
                  <TableCell scope="row" component="th">{labels[section][0]}</TableCell>
                  <TableCell align="right">{row[section].total}</TableCell>
                  <TableCell>{Object.entries(labels[section][1]).map(([key, label]) => `${label}: ${row[section][key]}`).join(' · ')}</TableCell>
                </TableRow>)}</TableBody>
              </Table>
            </TableContainer>
          </Stack>
        </AccordionDetails>
      </Accordion>)}
      {report.data.count > 25 && <Pagination page={page} count={Math.ceil(report.data.count / 25)} onChange={(_, value) => setPage(value)} />}
    </>}
  </Stack>;
}
