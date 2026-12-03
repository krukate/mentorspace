import { EmployeeAvatar } from '../components/EmployeeAvatar';
import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  Alert, Autocomplete, Button, CircularProgress, Dialog, DialogActions, DialogContent, DialogTitle,
  MenuItem, Pagination, Stack, Tab, Tabs, TextField, Typography,
} from '@mui/material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ROLES, type Role } from '../api/auth';
import { ApiError, apiFetch, apiList } from '../api/client';
import { useAuth } from '../app/auth';
import { DirectoryEditor, type Directory } from '../features/administration/DirectoryEditor';

type Lookup = { id: number; full_name: string };
type Employee = Lookup & {
  user_id: number; email: string; roles: Role[]; is_active: boolean;
  department: number | null; position: number | null; manager: number | null; manager_name: string | null;
};
type Saved = Employee & { access_document?: string };
type CreationRequest = Lookup & {
  email: string; requested_by_name: string | null; department_name: string | null;
  position_name: string | null; manager_name: string | null;
};

const path = '/api/v1/administration/employees/' as const;
const requestPath = '/api/v1/administration/employee-requests/' as const;
const roleNames: Record<Role, string> = {
  employee: 'Сотрудник', mentor: 'Наставник', manager: 'Руководитель', hr: 'HR', admin: 'Администратор',
};

function errorMessage(error: unknown) {
  const details = error instanceof ApiError ? error.details : null;
  const values = typeof details === 'string' ? [details] : details && typeof details === 'object' ? Object.values(details).flat() : [];
  return values.filter((value): value is string => typeof value === 'string').join(' ') || 'Не удалось сохранить изменения.';
}

function EmployeeEditor({ employee, directory, close, complete, requestSent }: {
  employee: Employee | null; directory: Directory; close: () => void;
  complete: (data: Saved) => void; requestSent: () => void;
}) {
  const { user, hasRole } = useAuth();
  const isAdmin = hasRole('admin');
  const requesting = !employee && !isAdmin;
  const [name, setName] = useState(employee?.full_name ?? '');
  const [email, setEmail] = useState('');
  const [department, setDepartment] = useState<number | ''>(employee?.department ?? '');
  const [position, setPosition] = useState<number | ''>(employee?.position ?? '');
  const [manager, setManager] = useState<Lookup | null>(employee?.manager && employee.manager_name ?
    { id: employee.manager, full_name: employee.manager_name } : null);
  const [search, setSearch] = useState('');
  const [roles, setRoles] = useState<Role[]>(employee?.roles ?? ['employee']);
  const [temporaryPassword, setTemporaryPassword] = useState('');
  const managers = useQuery({
    queryKey: ['staff-managers', user?.id, search],
    queryFn: () => apiFetch<Lookup[]>(`/api/v1/employees/search/?search=${encodeURIComponent(search)}`),
  });
  const detail = useQuery({
    queryKey: ['staff-employee-detail', user?.id, employee?.id],
    queryFn: () => apiFetch<{ programs: { id: number; title: string }[] }>(`${path}${employee?.id}/`),
    enabled: Boolean(employee),
  });
  const save = useMutation({
    gcTime: 0,
    mutationFn: async () => {
      const body = JSON.stringify({
        full_name: name, ...(!employee && { email }), department: department || null,
        position: position || null, manager: manager?.id ?? null,
        ...(manageAccess && (roles.length !== employee.roles.length || roles.some(role => !employee.roles.includes(role))) && { roles }),
        ...(!employee && isAdmin && { roles, temporary_password: temporaryPassword || undefined }),
      });
      if (requesting) {
        await apiFetch<CreationRequest>(requestPath, { method: 'POST', body });
        return;
      }
      return apiFetch<Saved>(employee ? `${path}${employee.id}/` : `${path}?credentials=docx`, { method: employee ? 'PATCH' : 'POST', body });
    },
    onSuccess: saved => saved ? complete(saved) : requestSent(),
  });
  const access = useMutation({
    gcTime: 0,
    mutationFn: (data: Record<string, unknown>) => apiFetch<Saved>(`${path}${employee?.id}/access/?credentials=docx`, {
      method: 'POST', body: JSON.stringify(data),
    }),
    onSuccess: complete,
  });
  const manageAccess = isAdmin && employee && employee.user_id !== user?.id;
  const busy = save.isPending || access.isPending;
  const error = save.error || access.error;

  return <Dialog open onClose={busy ? undefined : close} fullWidth maxWidth="sm">
    <DialogTitle><Stack direction="row" spacing={2} alignItems="center">{employee && <EmployeeAvatar employeeId={employee.id}>{employee.full_name[0]}</EmployeeAvatar>}{employee ? 'Карточка сотрудника' : requesting ? 'Запрос на создание сотрудника' : 'Новый сотрудник'}</Stack></DialogTitle>
    <form onSubmit={event => { event.preventDefault(); save.mutate(); }}>
      <DialogContent>
        <Stack spacing={2} sx={{ pt: 1 }}>
          <TextField required label="ФИО" value={name} onChange={event => setName(event.target.value)} />
          {employee ? <Typography>{employee.email} · {employee.is_active ? 'Активен' : 'Заблокирован'}</Typography> :
            <TextField required label="Электронная почта сотрудника" type="email" value={email} onChange={event => setEmail(event.target.value)} />}
          {(manageAccess || (!employee && isAdmin)) && (
            <Autocomplete multiple options={ROLES} value={roles} onChange={(_, value) => setRoles(value)}
              getOptionLabel={value => roleNames[value]} renderInput={params => <TextField {...params} label="Роли" />} />
          )}
          {employee && !manageAccess && <TextField label="Роли"
            value={employee.roles.map(role => roleNames[role]).join(', ') || 'Без роли'}
            slotProps={{ input: { readOnly: true } }}
            helperText={isAdmin ? 'Собственные роли изменяет другой администратор.' : 'Роли назначает администратор.'} />}
          {!employee && isAdmin && <>
            <TextField label="Временный пароль" type="password" autoComplete="new-password" value={temporaryPassword}
              onChange={event => setTemporaryPassword(event.target.value)}
              helperText="Оставьте поле пустым, чтобы сгенерировать пароль." />
          </>}
          <TextField select label="Подразделение" value={department}
            onChange={event => setDepartment(event.target.value ? Number(event.target.value) : '')}>
            <MenuItem value="">Не указано</MenuItem>{directory.departments.map(item => <MenuItem key={item.id} value={item.id}>{item.name}</MenuItem>)}
          </TextField>
          <TextField select label="Должность" value={position} onChange={event => setPosition(event.target.value ? Number(event.target.value) : '')}>
            <MenuItem value="">Не указана</MenuItem>{directory.positions.map(item => <MenuItem key={item.id} value={item.id}>{item.name}</MenuItem>)}
          </TextField>
          <Autocomplete options={(managers.data ?? []).filter(item => item.id !== employee?.id)}
            filterOptions={items => items} isOptionEqualToValue={(item, value) => item.id === value.id}
            getOptionLabel={item => item.full_name} value={manager} loading={managers.isFetching}
            onChange={(_, value) => setManager(value)}
            onInputChange={(_, value, reason) => { if (reason === 'input' || reason === 'clear') setSearch(value); }}
            renderInput={params => <TextField {...params} label="Руководитель" />} />
          {employee && <Stack gap={0.5}>
            <Typography variant="subtitle2">Участие в программах</Typography>
            {detail.isPending && <Typography color="text.secondary">Загрузка…</Typography>}
            {detail.isError && <Typography color="error">Не удалось загрузить программы.</Typography>}
            {detail.data?.programs.length === 0 && <Typography color="text.secondary">Нет программ.</Typography>}
            {detail.data?.programs.map(program => <Button key={program.id} component={Link} to={`/mentoring/programs/${program.id}`}
              sx={{ alignSelf: 'start' }}>{program.title}</Button>)}
          </Stack>}
          {manageAccess && <>
            <Stack direction="row" flexWrap="wrap" gap={1}>
              {employee.is_active && <Button disabled={busy} onClick={() => {
                if (window.confirm('Сбросить пароль и выдать новый временный пароль?')) access.mutate({ reset_password: true });
              }}>Сбросить пароль</Button>}
              <Button color={employee.is_active ? 'error' : 'primary'} disabled={busy} onClick={() => {
                if (!employee.is_active || window.confirm('Заблокировать вход сотрудника?')) access.mutate({ is_active: !employee.is_active });
              }}>{employee.is_active ? 'Заблокировать вход' : 'Восстановить доступ'}</Button>
            </Stack>
          </>}
          {error && <Alert severity="error">{errorMessage(error)}</Alert>}
        </Stack>
      </DialogContent>
      <DialogActions><Button disabled={busy} onClick={close}>Закрыть</Button>
        <Button type="submit" variant="contained" disabled={busy || !name.trim() || ((manageAccess || (!employee && isAdmin)) && !roles.length)}>
          {requesting ? 'Отправить администратору' : employee ? 'Сохранить карточку' : 'Создать сотрудника'}
        </Button></DialogActions>
    </form>
  </Dialog>;
}

export function StaffEmployeesPage() {
  const { user, hasRole } = useAuth();
  const client = useQueryClient();
  const isAdmin = hasRole('admin');
  const [params, setParams] = useSearchParams();
  const requestId = params.get('request');
  const requestedTab = params.get('tab');
  const tab = !isAdmin ? 'employees' : requestId ? 'requests'
    : requestedTab === 'requests' || requestedTab === 'departments' || requestedTab === 'positions' ? requestedTab : 'employees';
  const [selected, setSelected] = useState<Employee | null | undefined>(undefined);
  const [download, setDownload] = useState<{url: string; name: string} | null>(null);
  useEffect(() => () => {
    if (download) URL.revokeObjectURL(download.url);
  }, [download]);
  const [notice, setNotice] = useState('');
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [department, setDepartment] = useState('');
  const [position, setPosition] = useState('');
  const [active, setActive] = useState('');
  const allow = hasRole('hr', 'admin');
  const query = new URLSearchParams({ page: String(page) });
  for (const [field, value] of Object.entries({ search, department, position, active })) {
    if (value.trim()) query.set(field, value.trim());
  }
  const directory = useQuery({
    queryKey: ['staff-directory', user?.id], enabled: allow,
    queryFn: () => apiFetch<Directory>(`${path}options/`),
  });
  const employees = useQuery({
    queryKey: ['staff-employees', user?.id, query.toString()], enabled: allow && tab === 'employees',
    queryFn: () => apiFetch<{ count: number; results: Employee[] }>(`${path}?${query}`),
  });
  const requests = useQuery({
    queryKey: ['staff-employee-requests', user?.id],
    enabled: isAdmin && tab === 'requests',
    queryFn: () => apiList<CreationRequest>(requestPath),
  });
  function complete(saved: Saved) {
    setSelected(undefined);
    if (saved.access_document) {
      const bytes = Uint8Array.from(atob(saved.access_document), char => char.charCodeAt(0));
      const file = new Blob([bytes], { type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' });
      const url = URL.createObjectURL(file);
      const name = `MentorSpace — ${saved.full_name.replace(/[<>:"/\\|?*]/g, '_').slice(0, 80)} — доступ.docx`;
      setDownload({url, name});
      const link = document.createElement('a');
      link.href = url;
      link.download = name;
      document.body.appendChild(link);
      link.click();
      link.remove();
    } else {
      setDownload(null);
    }
    setPage(1);
    void client.invalidateQueries({ queryKey: ['staff-employees'] });
  }
  const approve = useMutation({
    gcTime: 0,
    mutationFn: async (id: number) => {
      const saved = await apiFetch<Saved>(`${requestPath}${id}/complete/?credentials=docx`, {method:'POST'});
      complete(saved);
    },
    onSuccess: () => {
      setNotice('Сотрудник создан.');
      void client.invalidateQueries({ queryKey: ['staff-employee-requests'] });
    },
    onError: () => void client.invalidateQueries({ queryKey: ['staff-employee-requests'] }),
  });

  if (!allow) return <Alert severity="warning">Раздел доступен HR и администратору.</Alert>;
  return <Stack spacing={2}>
    <Typography variant="h4" component="h1">Сотрудники и справочники</Typography>
    {notice && <Alert severity="success" onClose={() => setNotice('')}>{notice}</Alert>}
    {download && isAdmin && <Alert severity="success" onClose={() => setDownload(null)}>
      Карточка доступа готова. <a href={download.url} download={download.name}>Скачать DOCX</a>
    </Alert>}
    <Tabs value={tab} onChange={(_, value: typeof tab) => {
      setParams(previous => {
        const next = new URLSearchParams(previous);
        next.delete('request');
        if (value === 'employees') next.delete('tab');
        else next.set('tab', value);
        return next;
      }, { replace: true });
    }} variant="scrollable" aria-label="Администрирование сотрудников">
      <Tab value="employees" label="Сотрудники" />
      {isAdmin && <Tab value="requests" label="Запросы на создание" />}
      {isAdmin && <Tab value="departments" label="Подразделения" />}
      {isAdmin && <Tab value="positions" label="Должности" />}
    </Tabs>
    {tab !== 'requests' && directory.isPending && <CircularProgress aria-label="Загрузка справочников" />}
    {tab !== 'requests' && directory.isError && <Alert severity="error">Не удалось загрузить справочники.</Alert>}
    {directory.data && (tab === 'departments' || tab === 'positions') && <DirectoryEditor key={tab} kind={tab} directory={directory.data} />}
    {tab === 'requests' && <>
      {requests.isPending && <CircularProgress aria-label="Загрузка запросов" />}
      {requests.isError && <Alert severity="error">Не удалось загрузить запросы.</Alert>}
      {approve.isError && <Alert severity="error" onClose={approve.reset}>{errorMessage(approve.error)}</Alert>}
      {requests.data?.length === 0 && <Typography color="text.secondary">Нет ожидающих запросов.</Typography>}
      {requests.data?.map(item => <Stack key={item.id} direction={{ xs: 'column', sm: 'row' }} gap={2}
        justifyContent="space-between" alignItems={{ sm: 'center' }}
        sx={{ p: 1.5, border: 1, borderColor: requestId === String(item.id) ? 'primary.main' : 'divider', borderRadius: 2 }}>
        <Stack sx={{ minWidth: 0 }}>
          <Typography fontWeight={700}>{item.full_name}</Typography>
          <Typography variant="body2" sx={{ overflowWrap: 'anywhere' }}>{item.email}</Typography>
          {item.requested_by_name && <Typography variant="body2">Запросил(а) {item.requested_by_name}</Typography>}
          {(item.department_name || item.position_name) &&
            <Typography variant="body2">{[item.department_name, item.position_name].filter(Boolean).join(' · ')}</Typography>}
          {item.manager_name && <Typography variant="body2">Руководитель — {item.manager_name}</Typography>}
        </Stack>
        <Button disabled={approve.isPending} onClick={() => approve.mutate(item.id)}>Создать сотрудника</Button>
      </Stack>)}
    </>}
    {tab === 'employees' && <>
      <Stack direction={{ xs: 'column', lg: 'row' }} flexWrap="wrap" gap={2}>
        <TextField label="Поиск по ФИО или почте" value={search} onChange={event => { setSearch(event.target.value); setPage(1); }} />
        <TextField select label="Подразделение" value={department} sx={{ minWidth: 170 }}
          onChange={event => { setDepartment(event.target.value); setPage(1); }}>
          <MenuItem value="">Все</MenuItem>
          {directory.data?.departments.map(item => <MenuItem key={item.id} value={String(item.id)}>{item.name}</MenuItem>)}
        </TextField>
        <TextField select label="Должность" value={position} sx={{ minWidth: 170 }}
          onChange={event => { setPosition(event.target.value); setPage(1); }}>
          <MenuItem value="">Все</MenuItem>
          {directory.data?.positions.map(item => <MenuItem key={item.id} value={String(item.id)}>{item.name}</MenuItem>)}
        </TextField>
        <TextField select label="Статус" value={active} sx={{ minWidth: 150 }}
          onChange={event => { setActive(event.target.value); setPage(1); }}>
          <MenuItem value="">Все</MenuItem><MenuItem value="true">Активные</MenuItem><MenuItem value="false">Заблокированные</MenuItem>
        </TextField>
        <Button variant="contained" onClick={() => setSelected(null)} disabled={!directory.data}>
          {isAdmin ? 'Добавить сотрудника' : 'Запросить создание сотрудника'}
        </Button>
      </Stack>
      {employees.isPending && <CircularProgress aria-label="Загрузка сотрудников" />}
      {employees.isError && <Alert severity="error">Не удалось загрузить сотрудников.</Alert>}
      {employees.data?.count === 0 && <Typography color="text.secondary">Сотрудники не найдены.</Typography>}
      {employees.data?.results.map(item => <Stack key={item.id} direction="row" gap={2} justifyContent="space-between"
        alignItems="center" sx={{ p: 1.5, border: 1, borderColor: 'divider', borderRadius: 2 }}>
        <Stack sx={{ minWidth: 0 }}><Typography fontWeight={700}>{item.full_name}</Typography>
          <Typography variant="body2" sx={{ overflowWrap: 'anywhere' }}>
            {item.email} · {item.roles.map(role => roleNames[role]).join(', ') || 'Без роли'}{!item.is_active && ' · Заблокирован'}
          </Typography>
        </Stack>
        <Button onClick={() => setSelected(item)} disabled={!directory.data}>Карточка</Button>
      </Stack>)}
      {(employees.data?.count ?? 0) > 25 && <Pagination page={page} count={Math.ceil((employees.data?.count ?? 0) / 25)}
        onChange={(_, value) => setPage(value)} />}
    </>}
    {selected !== undefined && directory.data && <EmployeeEditor employee={selected} directory={directory.data}
      close={() => setSelected(undefined)} complete={complete} requestSent={() => {
        setSelected(undefined);
        setNotice('Запрос отправлен администратору.');
      }} />}
  </Stack>;
}
