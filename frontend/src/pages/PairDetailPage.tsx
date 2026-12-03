import { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { Accordion, AccordionDetails, AccordionSummary, Alert, Button, Card, CardContent, Stack, TextField, Typography, LinearProgress, MenuItem }  from '@mui/material';
import { apiFetch, apiList } from '../api/client';
import { useAuth } from '../app/auth';
import { openChat } from '../features/mentoring/openChat';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { type Pair, type Profile } from '../features/mentoring/api';
import { Status } from '../features/mentoring/common';
import { FeedbackProgress, type FeedbackEntry } from '../features/surveys/FeedbackProgress';
import { PairTaskCard, type PairTask, type TaskHistoryEntry } from '../features/mentoring/PairTaskCard';
import { readableError } from '../features/surveys/api';
type Stage={id:number;status:string;stage_title:string};type Summary={tasks_total:number;tasks_completed:number;task_progress:number;tasks_overdue:number;sessions_held:number;stages_completed:number;stages_total:number};type Goal={id:number;title:string;status:string;accepted_tasks:number};type Event={type:string;created_at:string;details:Record<string,unknown>};
type Option = { id: number; title: string; goal__title?: string };
export function PairDetailPage(){
 const {id}=useParams();
 return id ? <PairDetail key={id} id={id} /> : <Alert severity="error">Пара не найдена.</Alert>;
}

function PairDetail({id}:{id:string}){
 const { hash } = useLocation();
 const navigate=useNavigate();
 const [params, setParams] = useSearchParams();
 const workOpen = params.get('details') === 'work';
 function showWork(open: boolean) {
   const next = new URLSearchParams(params);
   if (open) next.set('details', 'work');
   else next.delete('details');
   setParams(next, { replace: true });
 }
 const {user,hasRole}=useAuth();const [pair,setPair]=useState<Pair|null>(null),[tasks,setTasks]=useState<PairTask[]>([]),[history,setHistory]=useState<Record<number,TaskHistoryEntry[]>>({});
 const [stages,setStages]=useState<Stage[]>([]),[summary,setSummary]=useState<Summary|null>(null),[goals,setGoals]=useState<Goal[]>([]),[events,setEvents]=useState<Event[]>([]),[goal,setGoal]=useState(''),[linkType,setLinkType]=useState('goal'),[criteria,setCriteria]=useState(''),[due,setDue]=useState(''),[reason,setReason]=useState(''),[replacement,setReplacement]=useState('');
 const [start,setStart]=useState(''),[end,setEnd]=useState('');
 const makePlan=useMutation({
   mutationFn:()=>apiFetch<{id:number}>(`/api/v1/mentoring/pairs/${id}/plan/`,{method:'POST',body:JSON.stringify({period_start:start,period_end:end})}),
   onSuccess:plan=>navigate(`/plans/${plan.id}`),
   onError:err=>setError(readableError(err)),
 });
 const [title,setTitle]=useState(''),[description,setDescription]=useState(''),[error,setError]=useState('');
 const [taskNotice, setTaskNotice] = useState('');
 const createTask = useMutation({
   mutationFn: () => apiFetch(`/api/v1/mentoring/pairs/${id}/tasks/`, {method:'POST',
     body:JSON.stringify({title,description,acceptance_criteria:criteria,due_at:due?new Date(due).toISOString():null,
       ...(goal?{[linkType]:Number(goal)}:{})})}),
   onMutate: () => {setError(''); setTaskNotice('');},
   onSuccess: async () => {
     setTitle(''); setDescription(''); setCriteria(''); setDue(''); setGoal(''); setLinkType('goal');
     setTaskNotice('Задача создана');
     try { await refreshTaskViews(); } catch (e) { setError(readableError(e)); }
   },
   onError: e => setError(readableError(e)),
 });
 const removeTask = useMutation({
   mutationFn: (taskId:number) => apiFetch(`/api/v1/mentoring/tasks/${taskId}/`, {method:'DELETE'}),
   onSuccess: async () => { setTaskNotice('Задача удалена'); await refreshTaskViews(); },
   onError: e => setError(readableError(e)),
 });
 const client = useQueryClient();
 const feedback = useQuery({
   queryKey: ['pair-feedback', user?.id, id],
   queryFn: () => apiFetch<FeedbackEntry[]>(`/api/v1/surveys/pairs/${id}/feedback/`),
 });
 const publish = useMutation({
   mutationFn: (taskId: number) => apiFetch(`/api/v1/surveys/tasks/${taskId}/feedback/`, { method: 'POST' }),
   onSuccess: () => {
     void client.invalidateQueries({ queryKey: ['pair-feedback', user?.id, id] });
     void client.invalidateQueries({ queryKey: ['plan-mentoring-outcome'] });
   },
 });
 const isMentor=pair?.mentor===user?.employee_id&&Boolean(pair);
 const isMentee=pair?.mentee===user?.employee_id&&Boolean(pair);
 const canManage=pair?.status==='active'&&hasRole('hr','admin','manager');
 const taskOptions=useQuery({
   queryKey:['pair-task-options',user?.id,id],enabled:isMentor&&pair?.status==='active',
   queryFn:()=>apiFetch<{goals:Option[];activities:Option[]}>(`/api/v1/mentoring/pairs/${id}/task-options/`),
 });
 const mentorOptions=useQuery({
   queryKey:['pair-replacement',user?.id,id],enabled:Boolean(canManage&&pair),
   queryFn:()=>apiFetch<Profile[]>(`/api/v1/mentoring/candidates/?program_id=${pair?.program}&mentee_id=${pair?.mentee}`),
 });
 async function refresh() {
   const current = await apiFetch<Pair>(`/api/v1/mentoring/pairs/${id}/`);
   setPair(current);
 }
 async function refreshTasks() {
   const taskList = await apiList<PairTask>(`/api/v1/mentoring/pairs/${id}/tasks/`);
   const entries = await Promise.all(taskList.map(task => apiFetch<TaskHistoryEntry[]>(`/api/v1/mentoring/tasks/${task.id}/history/`)));
   setTasks(taskList);
   setHistory(Object.fromEntries(taskList.map((task, index) => [task.id, entries[index]])));
 }
 async function refreshWork() {
   const base = `/api/v1/mentoring/pairs/${id}` as const;
   const [stages, summary, goals, events] = await Promise.all([
     apiFetch<Stage[]|{results:Stage[]}>(`${base}/stages/`),
     apiFetch<Summary>(`${base}/summary/`),
     apiFetch<Goal[]>(`${base}/idp/`),
     apiFetch<Event[]>(`${base}/events/`),
   ]);
   setStages(Array.isArray(stages) ? stages : stages.results);
   setSummary(summary);
   setGoals(goals);
   setEvents(events);
 }
 useEffect(() => {
   refresh().catch(() => setError('Не удалось загрузить пару'));
   refreshTasks().catch(() => setError('Не удалось загрузить задания.'));
 }, [id]);
 useEffect(() => {
   if (workOpen && pair) refreshWork().catch(() => setError('Не удалось загрузить задания и историю пары.'));
 }, [id, workOpen, pair?.id]);
 useEffect(() => {
   if (/^#task-\d+$/.test(hash)) document.getElementById(hash.slice(1))?.scrollIntoView({ block: 'start' });
 }, [hash, tasks, pair?.id]);
 async function refreshTaskViews() {
   await refreshTasks();
   if (workOpen) await refreshWork();
 }
 async function post(url: `/api/${string}`, data: object) {
   try {
     setError('');
     await apiFetch(url, { method: 'POST', body: JSON.stringify(data) });
     await Promise.all([refresh(), refreshTaskViews()]);
     void client.invalidateQueries({ queryKey: ['plan-mentoring-outcome'] });
     return true;
   } catch (error) {
     setError(readableError(error));
     return false;
   }
 }
 if(!pair)return <Typography>{error||'Загрузка...'}</Typography>;
 return <Stack spacing={3}><Button component={Link} to="/mentoring/pairs" sx={{alignSelf:'start'}}>К списку пар</Button>
 <Typography variant="h4" component="h1">Наставническая пара</Typography>
 <Typography>{pair.mentor_name} · {pair.mentee_name}</Typography>
 <Stack direction="row" gap={2} flexWrap="wrap" alignItems="center">
   <Button component={Link} to={`/mentoring/programs/${pair.program}`}>{pair.program_title}</Button><Status value={pair.status}/>
 </Stack>{error&&<Alert severity="error">{error}</Alert>}
 {pair.plan_id && <Button variant="contained" component={Link} to={`/plans/${pair.plan_id}`}>Открыть ИПР</Button>}
 {isMentor && pair.status==='active' && !pair.plan_id && <Card><CardContent><Stack spacing={2}>
   <Typography variant="h6">ИПР ученика</Typography>
   <TextField type="date" label="Начало ИПР" slotProps={{inputLabel:{shrink:true}}} value={start} onChange={e=>setStart(e.target.value)}/>
   <TextField type="date" label="Окончание ИПР" slotProps={{inputLabel:{shrink:true}}} value={end} onChange={e=>setEnd(e.target.value)}/>
   <Button variant="contained" disabled={makePlan.isPending||!start||!end||end<start} onClick={()=>makePlan.mutate()}>Создать ИПР</Button>
 </Stack></CardContent></Card>}
 {(isMentor || isMentee) && user?.employee_id != null && <Button onClick={()=>openChat('pair',pair.id)}>Открыть чат пары</Button>}
 <Stack spacing={2}>
   <Typography variant="h5" component="h2">Задания наставничества</Typography>
   {feedback.isError && <Alert severity="error" action={<Button onClick={() => void feedback.refetch()}>Повторить</Button>}>
     Не удалось загрузить состояние обратной связи.
   </Alert>}
 {pair.status==='active'&&isMentor&&<Card><CardContent><Stack spacing={2}><Typography variant="h6">Новое задание</Typography><TextField label="Название" value={title} onChange={e=>setTitle(e.target.value)}/><TextField multiline label="Описание" value={description} onChange={e=>setDescription(e.target.value)}/><TextField label="Срок сдачи" type="datetime-local" slotProps={{inputLabel:{shrink:true}}} value={due} onChange={e=>setDue(e.target.value)}/><TextField select label="Связь с ИПР" value={linkType} onChange={e=>{setLinkType(e.target.value);setGoal('');}} SelectProps={{native:true}}><option value="goal">Цель ИПР</option><option value="activity">Мероприятие ИПР</option></TextField><TextField select label={linkType==='goal'?'Цель ИПР':'Мероприятие ИПР'} value={goal}
   error={taskOptions.isError} helperText={taskOptions.isError ? 'Не удалось загрузить варианты ИПР.' :
     taskOptions.isSuccess && !(linkType === 'goal' ? taskOptions.data.goals : taskOptions.data.activities).length
       ? 'Цели и мероприятия появятся после утверждения ИПР.' : undefined}
   onChange={e=>setGoal(e.target.value)}><MenuItem value="">Без связи с ИПР</MenuItem>
   {(linkType==='goal'?taskOptions.data?.goals:taskOptions.data?.activities)?.map(item=>
     <MenuItem key={item.id} value={String(item.id)}>{item.goal__title ? `${item.goal__title} · ` : ''}{item.title}</MenuItem>)}</TextField><TextField label="Критерии приёмки" multiline value={criteria} onChange={e=>setCriteria(e.target.value)}/><Button variant="contained" disabled={createTask.isPending||!title.trim()||!description.trim()} onClick={()=>createTask.mutate()}>Создать задание</Button></Stack></CardContent></Card>}
   {taskNotice && <Alert severity="success" onClose={()=>setTaskNotice('')}>{taskNotice}</Alert>}
   {tasks.length === 0 ? <Typography color="text.secondary">Заданий ещё нет</Typography> : tasks.map(task => {
     const entries = feedback.data?.filter(entry => entry.task === task.id) ?? [];
     return <PairTaskCard key={task.id} task={task} active={pair.status === 'active'} isMentor={isMentor}
       isMentee={isMentee} history={history[task.id] ?? []} post={post} reload={refreshTaskViews}>
       <FeedbackProgress entries={entries} />
       {(isMentor || (hasRole('manager') && pair.mentee_manager===user?.employee_id)) &&
         <Button color="error" disabled={removeTask.isPending} onClick={()=>{
           if(window.confirm(`Удалить задачу «${task.title}»?`)) removeTask.mutate(task.id);
         }}>Удалить задачу</Button>}
       {task.status === 'completed'  && hasRole('hr', 'admin') && feedback.isSuccess && entries.length < 2 &&
         <Button variant="contained" sx={{ alignSelf: 'start' }} disabled={publish.isPending}
           onClick={() => publish.mutate(task.id)}>Назначить обратную связь</Button>}
       {publish.isError && publish.variables === task.id && <Alert severity="error">{readableError(publish.error)}</Alert>}
     </PairTaskCard>;
   })}
 </Stack>
 {canManage&&<Card><CardContent><Stack spacing={2}><Typography variant="h6">Завершение пары</Typography><TextField label="Причина завершения" value={reason} onChange={e=>setReason(e.target.value)}/><Button color="error" disabled={!reason.trim()} onClick={()=>post(`/api/v1/mentoring/pairs/${id}/complete/`,{reason})}>Завершить наставничество</Button><TextField select label="Новый наставник" value={replacement} onChange={e=>setReplacement(e.target.value)}
   error={mentorOptions.isError} helperText={mentorOptions.isError?'Не удалось загрузить кандидатов.':undefined}>
   <MenuItem value="">Выберите наставника</MenuItem>{mentorOptions.data?.filter(item=>item.employee!==pair.mentor).map(item=>
     <MenuItem key={item.id} value={String(item.employee)}>{item.employee_name}</MenuItem>)}</TextField><Button disabled={!reason.trim()||!replacement} onClick={()=>post(`/api/v1/mentoring/pairs/${id}/replace-mentor/`,{reason,mentor_id:Number(replacement)})}>Сменить наставника (история сохраняется)</Button></Stack></CardContent></Card>}
 <Accordion expanded={workOpen} onChange={(_, expanded) => showWork(expanded)} disableGutters>
   <AccordionSummary expandIcon={<span aria-hidden="true">⌄</span>}>Этапы и история пары</AccordionSummary>
   <AccordionDetails><Stack spacing={2}>
 {summary&&<Card><CardContent><Typography variant="h6">Результаты пары</Typography><Typography>Принято заданий: {summary.tasks_completed} из {summary.tasks_total}, просрочено: {summary.tasks_overdue}</Typography><LinearProgress variant="determinate" value={summary.task_progress} sx={{my:2}}/><Typography>Проведено встреч: {summary.sessions_held}; завершено этапов: {summary.stages_completed} из {summary.stages_total}</Typography></CardContent></Card>}
 <Card><CardContent><Typography variant="h6">Этапы программы</Typography>{stages.length===0?<Typography>Нет этапов</Typography>:stages.map(st=><Stack direction="row" gap={2} alignItems="center" key={st.id}><Typography>{st.stage_title}</Typography><Status value={st.status}/>{isMentor&&pair.status==='active'&&st.status!=='completed'&&<Button onClick={()=>post(`/api/v1/mentoring/pair-stages/${st.id}/transition/`,{status:st.status==='pending'?'in_progress':'completed'})}>Следующий статус</Button>}</Stack>)}</CardContent></Card>
 <Card><CardContent><Typography variant="h6">Цели ИПР, связанные с заданиями пары</Typography>{goals.length===0?<Typography>Нет связанных целей</Typography>:goals.map(g=><Typography key={g.id}>{g.title}: принято заданий {g.accepted_tasks}. Оценка цели отдельно.</Typography>)}</CardContent></Card>
 <Card><CardContent><Typography variant="h6">История взаимодействий</Typography>{events.length===0?<Typography>Нет событий</Typography>:events.map((e,i)=><Typography key={i}>{new Date(e.created_at).toLocaleString('ru-RU')} · {e.type}</Typography>)}</CardContent></Card>
   </Stack></AccordionDetails>
 </Accordion>
 </Stack>;
}
