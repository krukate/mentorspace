import { useCallback, useEffect, useState } from 'react';
import { Accordion, AccordionDetails, AccordionSummary, Alert, Autocomplete, Button, Card, CardContent, CircularProgress, MenuItem, Stack, TextField, Typography } from '@mui/material';
import { Link as RouterLink } from 'react-router-dom';
import { useAuth } from '../app/auth';
import {
  cancelAssignment, createAssignment, createGrant, listAssignments, listGrants, listTemplates,
  listSurveyPairs, listSurveyPrograms, readableError, revokeGrant, searchSurveyEmployees,
  type AccessGrant, type Assignment, type SurveyEmployee, type SurveyPair, type SurveyProgram, type Template,
} from '../features/surveys/api';

const id = (value: string) => value ? Number(value) : null;
const beginningOfDay = (date: string) => new Date(`${date}T00:00:00`).toISOString();
const endOfDay = (date: string) => new Date(`${date}T23:59:59.999`).toISOString();
const fullDate = (date: string | null) => date ? new Date(date).toLocaleDateString('ru-RU') : 'без ограничения';

export function SurveyAssignmentsPage() {
  const { user, hasRole } = useAuth();
  const isStaff = hasRole('hr', 'admin');
  const isAdmin = hasRole('admin');
  const me = user?.employee_id ?? null;

  const [templates, setTemplates] = useState<Template[]>([]);
  const [assignments, setAssignments] = useState<Assignment[]>([]);
  const [grants, setGrants] = useState<AccessGrant[]>([]);
  const [programs, setPrograms] = useState<SurveyProgram[]>([]);
  const [pairs, setPairs] = useState<SurveyPair[]>([]);
  const [employees, setEmployees] = useState<SurveyEmployee[]>([]);
  const [recipients, setRecipients] = useState<SurveyEmployee[]>([]);
  const [search, setSearch] = useState('');

  const [template, setTemplate] = useState('');
  const [respondent, setRespondent] = useState<SurveyEmployee | null>(null);
  const [program, setProgram] = useState('');
  const [pair, setPair] = useState('');
  const [phase, setPhase] = useState<'baseline' | 'followup'>('baseline');
  const [start, setStart] = useState('');
  const [end, setEnd] = useState('');

  const [grantOwner, setGrantOwner] = useState<SurveyEmployee | null>(null);
  const [grantRecipient, setGrantRecipient] = useState<SurveyEmployee | null>(null);
  const [grantProgram, setGrantProgram] = useState('');
  const [grantPair, setGrantPair] = useState('');

  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    const [t, a, g, p, pairsResult] = await Promise.all([
      listTemplates(), listAssignments(), isAdmin ? listGrants() : Promise.resolve([]), listSurveyPrograms(), listSurveyPairs(),
    ]);
    setTemplates(t);
    setAssignments(a);
    setGrants(g);
    setPrograms(p);
    setPairs(pairsResult);
  }, [isAdmin]);

  useEffect(() => {
    refresh().catch((e) => setError(readableError(e))).finally(() => setLoading(false));
  }, [refresh]);

  useEffect(() => {
    let alive = true;
    const timer = setTimeout(() => {
      searchSurveyEmployees(search).then((rows) => {
        if (alive) setEmployees(rows);
      }).catch((e) => { if (alive) setError(readableError(e)); });
    }, 250);
    return () => { alive = false; clearTimeout(timer); };
  }, [search]);

  async function handle(action: () => Promise<unknown>, message: string) {
    setError(''); setNotice(''); setBusy(true);
    try { await action(); await refresh(); setNotice(message); }
    catch (e) { setError(readableError(e)); }
    finally { setBusy(false); }
  }

  const findEmployee = (employeeId: number) => employees.find(e => e.id === employeeId)
    ?? { id: employeeId, full_name: pairs.find(p => p.mentor === employeeId)?.mentor_name
      ?? pairs.find(p => p.mentee === employeeId)?.mentee_name
      ?? `Сотрудник №${employeeId}` };
  const employeeName = (employeeId: number) => findEmployee(employeeId).full_name;
  const pairOptions = pairs.filter(p => (p.status === 'active' || (isStaff && p.status === 'completed'))
    && (isStaff || p.mentor === me) && (!program || p.program === Number(program)));
  const selectedPair = pairs.find(p => String(p.id) === pair);
  const pending = assignments.filter(a => a.status === 'pending');
  const activeTemplates = templates.filter(item => item.is_active && item.question_count > 0);
  const selectedTemplate = template || (activeTemplates.length === 1 ? String(activeTemplates[0].id) : '');
  const periodValid = Boolean(start && end && end >= start);

  return <Stack gap={3}>
    <Button component={RouterLink} to="/surveys" sx={{ alignSelf: 'start' }}>К анкетам</Button>
    <Typography variant="h4" fontWeight={750}>Назначения анкет</Typography>
    {error && <Alert severity="error" onClose={() => setError('')}>{error}</Alert>}
    {notice && <Alert severity="success" onClose={() => setNotice('')}>{notice}</Alert>}
    {loading && <CircularProgress />}

    <Card variant="outlined"><CardContent><Stack gap={2}>
      <Typography variant="h6">Назначить анкету</Typography>
      <TextField select fullWidth label="Шаблон" value={selectedTemplate} onChange={e => setTemplate(e.target.value)}>
        {activeTemplates.map(t => <MenuItem key={t.id} value={String(t.id)}>{t.title}</MenuItem>)}
      </TextField>
      <Autocomplete<SurveyEmployee> filterOptions={options => options} options={employees} value={respondent}
        isOptionEqualToValue={(a, b) => a.id === b.id}
        getOptionLabel={o => o.full_name}
        onInputChange={(_, value, reason) => { if (reason === 'input' || reason === 'clear') setSearch(value); }}
        onChange={(_, value) => setRespondent(value)}
        renderInput={params => <TextField {...params} label="Получатель анкеты (поиск по ФИО)" />}
      />
      {isStaff && <Autocomplete multiple options={employees} value={recipients}
        filterOptions={options=>options} getOptionLabel={option=>option.full_name}
        isOptionEqualToValue={(a,b)=>a.id===b.id}
        onInputChange={(_,value,reason)=>{if(reason==='input'||reason==='clear') setSearch(value);}}
        onChange={(_,value)=>setRecipients(value)}
        renderInput={params=><TextField {...params} label="Кому ещё отправить результат" helperText="HR получает ответы автоматически."/>}/>}
      <Stack direction={{ xs: 'column', sm: 'row' }} gap={2}>
        <TextField fullWidth required label="Дата начала" type="date" value={start} onChange={e => setStart(e.target.value)} InputLabelProps={{ shrink: true }} />
        <TextField fullWidth required label="Дата окончания" type="date" value={end} onChange={e => setEnd(e.target.value)} inputProps={{ min: start || undefined }} InputLabelProps={{ shrink: true }} />
      </Stack>
      {start && end && !periodValid && <Alert severity="warning">Дата окончания не может быть раньше даты начала.</Alert>}
      <Accordion disableGutters>
        <AccordionSummary expandIcon={<span aria-hidden="true">⌄</span>}>
          {phase === 'followup' ? 'Повторная диагностика' : 'Привязка к программе или повторная диагностика'}{pair ? ' · С парой' : program ? ' · С программой' : ''}
        </AccordionSummary>
        <AccordionDetails><Stack gap={2}>
      <TextField select fullWidth label="Программа наставничества" value={program}
        onChange={e => { setProgram(e.target.value); setPair(''); }}>
        <MenuItem value="">Без программы</MenuItem>
        {programs.map(p => <MenuItem key={p.id} value={String(p.id)}>{p.title}</MenuItem>)}
      </TextField>
      <TextField select fullWidth label="Пара наставник — подопечный" value={pair}
        onChange={e => {
          const value = e.target.value; setPair(value);
          const chosen = pairs.find(p => p.id === Number(value));
          if (chosen) {
            setProgram(String(chosen.program));
            if (!isStaff) setRespondent(findEmployee(chosen.mentee));
          }
        }}>
        <MenuItem value="">Без пары</MenuItem>
        {pairOptions.map(p => <MenuItem key={p.id} value={String(p.id)}>{p.mentor_name} — {p.mentee_name} ({p.program_title})</MenuItem>)}
      </TextField>
      {selectedPair && <Typography variant="body2" color="text.secondary">Участники пары: {selectedPair.mentor_name} и {selectedPair.mentee_name}. Программа подставлена автоматически.</Typography>}
      <TextField fullWidth select label="Вид диагностики" value={phase} onChange={e => setPhase(e.target.value as 'baseline' | 'followup')}>
        <MenuItem value="baseline">Первичная</MenuItem><MenuItem value="followup">Повторная</MenuItem>
      </TextField>
        </Stack></AccordionDetails>
      </Accordion>
      <Button variant="contained" disabled={busy || !selectedTemplate || !respondent || !periodValid
        || Boolean(selectedPair && respondent && ![selectedPair.mentor, selectedPair.mentee].includes(respondent.id))}
        onClick={() => handle(() => createAssignment({
          result_recipients: recipients.map(person=>person.id), template: Number(selectedTemplate), respondent: respondent!.id, phase,
          program: id(program), pair: id(pair), starts_at: beginningOfDay(start), due_at: endOfDay(end),
        }), 'Анкета назначена')}>
        Назначить анкету
      </Button>
    </Stack></CardContent></Card>

    <Card variant="outlined"><CardContent><Stack gap={2}>
      <Typography variant="h6">Ожидающие назначения ({pending.length})</Typography>
      {!pending.length ? <Typography color="text.secondary">Нет ожидающих назначений.</Typography>
        : pending.map(a => <Stack key={a.id} direction={{ xs: 'column', sm: 'row' }}
          justifyContent="space-between" alignItems={{ sm: 'center' }} gap={1}>
          <Typography variant="body2">{a.template_title} · {employeeName(a.respondent)} · {a.phase === 'baseline' ? 'Первичная' : 'Повторная'} · Период: {fullDate(a.starts_at)} — {fullDate(a.due_at)}</Typography>
          <Button color="error" disabled={busy || !(isStaff || a.assigned_by === me)}
            onClick={() => handle(() => cancelAssignment(a.id), 'Назначение отменено')}>Отменить</Button>
        </Stack>)}
    </Stack></CardContent></Card>

    {isAdmin && <Accordion disableGutters>
      <AccordionSummary expandIcon={<span aria-hidden="true">⌄</span>}>Разрешения на просмотр ответов</AccordionSummary>
      <AccordionDetails><Stack gap={2}>
      <Alert severity="info">Выберите владельца ответов и сотрудника, которому нужен доступ.</Alert>
      <Autocomplete<SurveyEmployee> filterOptions={options => options} options={employees} value={grantOwner}
        getOptionLabel={o => o.full_name} isOptionEqualToValue={(a, b) => a.id === b.id}
        onInputChange={(_, value, reason) => { if (reason === 'input' || reason === 'clear') setSearch(value); }}
        onChange={(_, value) => { setGrantOwner(value); setGrantRecipient(null); setGrantPair(''); setGrantProgram(''); }}
        renderInput={params => <TextField {...params} label="Владелец ответов (поиск по ФИО)" />} />
      <TextField fullWidth select label="Пара, в рамках которой предоставляется доступ" value={grantPair}
        onChange={e => {
          setGrantPair(e.target.value);
          const selected = pairs.find(p => p.id === Number(e.target.value));
          setGrantProgram(selected ? String(selected.program) : '');
        }}>
        <MenuItem value="">Без пары</MenuItem>
        {pairs.filter(p => grantOwner && [p.mentor, p.mentee].includes(grantOwner.id)).map(p =>
          <MenuItem key={p.id} value={String(p.id)}>{p.mentor_name} — {p.mentee_name} ({p.program_title})</MenuItem>)}
      </TextField>
      <Autocomplete<SurveyEmployee> filterOptions={options => options} options={employees} value={grantRecipient}
        getOptionLabel={o => o.full_name} isOptionEqualToValue={(a, b) => a.id === b.id}
        onInputChange={(_, value, reason) => { if (reason === 'input' || reason === 'clear') setSearch(value); }}
        onChange={(_, value) => setGrantRecipient(value)}
        renderInput={params => <TextField {...params} label="Кому предоставить доступ (поиск по ФИО)" />} />
      <Button variant="outlined" disabled={busy || !grantOwner || !grantRecipient}
        onClick={() => handle(() => createGrant({
          respondent: grantOwner!.id, grantee: grantRecipient!.id,
          program: id(grantProgram), pair: id(grantPair), can_view_answers: true,
        }), 'Разрешение выдано')}>Предоставить доступ</Button>
      {!grants.length ? <Typography color="text.secondary">Разрешений пока нет.</Typography>
        : grants.map(g => <Stack key={g.id} direction={{ xs: 'column', sm: 'row' }}
          alignItems={{ sm: 'center' }} justifyContent="space-between" gap={1}>
          <Typography variant="body2">{employeeName(g.respondent)} → {employeeName(g.grantee)} · {g.pair ? `Пара №${g.pair}` : 'Без пары'} · {g.revoked_at ? 'Отозвано' : 'Действует'}</Typography>
          {!g.revoked_at && <Button disabled={busy} color="error"
            onClick={() => handle(() => revokeGrant(g.id), 'Доступ отозван')}>Отозвать</Button>}
        </Stack>)}
      </Stack></AccordionDetails>
    </Accordion>}
  </Stack>;
}
