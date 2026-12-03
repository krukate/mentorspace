import { EmployeeAvatar } from '../components/EmployeeAvatar';
import { useEffect, useMemo, useState } from 'react';
import { Alert,  Box, Button, Card, CardContent, Dialog, DialogActions, DialogContent, DialogTitle, Grid, MenuItem, Stack, TextField, Typography } from '@mui/material';
import { Link as RouterLink, useSearchParams } from 'react-router-dom';
import { useMutation, useQuery } from '@tanstack/react-query';
import { useAuth } from '../app/auth';
import { endpoint, list, send, type Pair, type Profile, type Program } from '../features/mentoring/api';
import { Empty, Loading, Status, useNotice } from '../features/mentoring/common';
import { apiFetch } from '../api/client';
import { PageHeading } from '../components/ui';
export function MentoringPairsPage(){
 const {hasRole,user}=useAuth();
 const [params, setParams] = useSearchParams();
 const canManage = hasRole('hr', 'admin', 'manager');
 const ownOnly = !canManage || params.get('scope') === 'mine';
 const mine = user?.employee_id;
 const [pairs,setPairs]=useState<Pair[]>([]);
 const initialProgram=params.get('program')??'';
 const [program,setProgram]=useState(initialProgram),[mentee,setMentee]=useState(''),[mentor,setMentor]=useState('');
 const [draft,setDraft]=useState<Pair|null>(null);
 const [publishAt,setPublishAt]=useState(''),[start,setStart]=useState(''),[end,setEnd]=useState('');
 const [withPlan,setWithPlan]=useState(false);
 const [loading,setLoading]=useState(true),[searchTerm,setSearchTerm]=useState(''),[statusFilter,setStatusFilter]=useState(''),[open,setOpen]=useState(Boolean(initialProgram&&canManage));
 const {notice,fail,ok}=useNotice();
 const dialogNotice=useNotice();
 const programs=useQuery({
   queryKey:['assignment-programs',user?.id],enabled:open,
   queryFn:()=>apiFetch<Pick<Program,'id'|'title'|'code'|'status'|'publish_pairs_at'>[]>(endpoint('assignment-programs/')),
 });
 const selected=programs.data?.find(item=>String(item.id)===program);
 const editQuery=draft ? `draft=${draft.id}` : '';
 const mentees=useQuery({
   queryKey:['assignment-mentees',user?.id,program,editQuery],enabled:open&&Boolean(program),staleTime:0,
   queryFn:()=>apiFetch<{id:number;full_name:string}[]>(endpoint(`programs/${program}/assignment-mentees/?${editQuery}`)),
 });
 const candidates=useQuery({
   queryKey:['assignment-candidates',user?.id,program,mentee,editQuery],enabled:open&&Boolean(program&&mentee),staleTime:0,
   queryFn:()=>apiFetch<Profile[]>(endpoint(`candidates/?program_id=${program}&mentee_id=${mentee}&${editQuery}`)),
 });
 const load=async()=>{try{setPairs(await list<Pair>('pairs/'))}catch(e){fail(e)}finally{setLoading(false)}};
 useEffect(()=>{
   void load();
   const timer=window.setInterval(()=>{if(document.visibilityState==='visible')void load()},10000);
   return ()=>window.clearInterval(timer);
 },[user?.id]);
 const assign=useMutation({
   mutationFn:()=>send('pairs/assign/','POST',{program_id:Number(program),mentee_id:Number(mentee),mentor_id:Number(mentor),draft_id:draft?.id,
     publish_at:publishAt&&!selected?.publish_pairs_at?new Date(publishAt).toISOString():undefined,
     plan:withPlan?{period_start:start,period_end:end}:undefined}),
   onSuccess:()=>{ok('Наставническая пара сохранена');setOpen(false);void load()},
   onError:dialogNotice.fail,
 });
 function openAssignment(pair:Pair|null=null){
   setDraft(pair);setProgram(pair?String(pair.program):'');setMentee(pair?String(pair.mentee):'');setMentor(pair?String(pair.mentor):'');
   setStart('');setEnd('');setPublishAt('');setWithPlan(false);assign.reset();dialogNotice.ok('');setOpen(true);
 }
 const filtered = useMemo(() => pairs.filter(pair => {
   const isParticipant = pair.mentor === mine || pair.mentee === mine;
   const searchable = `${pair.mentor_name} ${pair.mentee_name} ${pair.program_title}`.toLowerCase();
   return (!ownOnly || isParticipant) && (!statusFilter || pair.status === statusFilter)
     && searchable.includes(searchTerm.toLowerCase().trim());
 }), [pairs, ownOnly, mine, statusFilter, searchTerm]);
 return <Stack spacing={3}>
  <PageHeading title={ownOnly ? 'Мои наставнические пары' : 'Наставнические пары'} action={canManage &&
    <Button variant="contained" onClick={()=>openAssignment()}>Создать пару</Button>} />
  {notice}
  {canManage && <TextField select label="Показывать" size="small" sx={{ alignSelf: 'start', minWidth: 180 }}
    value={ownOnly ? 'mine' : 'all'} onChange={event => setParams(event.target.value === 'mine' ? { scope: 'mine' } : {})}>
    <MenuItem value="all">Все доступные пары</MenuItem>
    <MenuItem value="mine">Мои пары</MenuItem>
  </TextField>}
  <Card><CardContent><Grid container spacing={2}><Grid size={{xs:12,sm:8}}><TextField fullWidth label="Поиск по участнику или программе" value={searchTerm} onChange={e=>setSearchTerm(e.target.value)}/></Grid><Grid size={{xs:12,sm:4}}><TextField select fullWidth label="Состояние пары" value={statusFilter} onChange={e=>setStatusFilter(e.target.value)}><MenuItem value="">Все статусы</MenuItem>{[['active','Активна'],['completed','Завершена'],['cancelled','Отменена'],['planned','Запланирована']].map(([v,l])=><MenuItem key={v} value={v}>{l}</MenuItem>)}</TextField></Grid></Grid></CardContent></Card>
  {loading?<Loading/>:filtered.length===0?<Empty>Пары с выбранными параметрами не найдены</Empty>:<Grid container spacing={2}>{filtered.map(p=><Grid size={{xs:12,md:6}} key={p.id}><Card sx={{height:'100%'}}><CardContent><Stack gap={2}><Stack direction="row" alignItems="center" justifyContent="space-between"><Typography variant="body2">{p.mentor === mine ? 'Вы наставник' : p.mentee === mine ? 'Вы подопечный' : p.program_title}</Typography><Status value={p.status}/></Stack><Stack direction="row" alignItems="center" gap={1.5}><EmployeeAvatar employeeId={p.mentor} sx={{bgcolor:'action.selected',color:'primary.main'}}>{p.mentor_name[0]||'Н'}</EmployeeAvatar><Box minWidth={0} flex={1}><Typography fontWeight={750} noWrap>{p.mentor_name}</Typography><Typography variant="caption" color="text.secondary">Наставник</Typography></Box><Typography color="text.secondary">→</Typography><EmployeeAvatar employeeId={p.mentee} sx={{bgcolor:'action.hover',color:'success.main'}}>{p.mentee_name[0]||'С'}</EmployeeAvatar><Box minWidth={0} flex={1}><Typography noWrap fontWeight={750}>{p.mentee_name}</Typography><Typography variant="caption" color="text.secondary">Наставляемый</Typography></Box></Stack><Typography variant="body2" color="text.secondary">{(p.mentor === mine || p.mentee === mine) && p.program_title}</Typography><Button component={RouterLink} to={`/mentoring/pairs/${p.id}`} variant="outlined" fullWidth>Карточка пары</Button>{p.status==='planned'&&hasRole('hr','admin')&&<Button onClick={()=>openAssignment(p)}>Изменить состав пары</Button>}</Stack></CardContent></Card></Grid>)}</Grid>}
  <Dialog open={open} onClose={assign.isPending?undefined:()=>setOpen(false)} fullWidth maxWidth="sm">
    <DialogTitle>{draft?'Изменить пару':'Создать пару'}</DialogTitle>
    <DialogContent><Stack spacing={2} sx={{pt:1}}>
      {dialogNotice.notice}
      {programs.isError && <Alert severity="error">Не удалось загрузить программы.</Alert>}
      <TextField fullWidth select label="Программа" value={program} disabled={Boolean(draft)||programs.isFetching||assign.isPending||!programs.data?.length}
        helperText={programs.isFetching?'Загрузка программ…':programs.data?.length===0?'Сначала создайте программу во вкладке «Программы».':undefined}
        onChange={e=>{setProgram(e.target.value);setPublishAt('');setMentee('');setMentor('');dialogNotice.ok('')}}>
        {programs.data?.map(p=><MenuItem key={p.id} value={String(p.id)}>{p.title} · {p.code}</MenuItem>)}
      </TextField>
      <TextField fullWidth select label="Подопечный" value={mentee}
        disabled={!program||mentees.isFetching||assign.isPending||!mentees.data?.length} error={mentees.isError}
        helperText={mentees.isFetching?'Загрузка сотрудников…':mentees.isError?'Не удалось загрузить сотрудников.':mentees.data?.length===0?'Нет сотрудников, которым можно создать пару.':undefined}
        onChange={e=>{setMentee(e.target.value);setMentor('');dialogNotice.ok('')}}>
        {mentees.data?.map(x=><MenuItem key={x.id} value={String(x.id)}>{x.full_name}</MenuItem>)}
      </TextField>
      <TextField fullWidth select label="Наставник" value={mentor}
        disabled={!mentee||candidates.isFetching||assign.isPending||!candidates.data?.length} error={candidates.isError}
        helperText={candidates.isFetching?'Поиск наставников…':candidates.isError?'Не удалось загрузить наставников.':candidates.data?.length===0?'Нет наставников со свободными местами. Проверьте доступность и лимит подопечных в профиле наставника.':undefined}
        onChange={e=>{setMentor(e.target.value);dialogNotice.ok('')}}>
        {candidates.data?.map(x=><MenuItem key={x.id} value={String(x.employee)}>{x.employee_name}{x.specialization&&` · ${x.specialization}`} · {x.active_pairs}/{x.capacity}</MenuItem>)}
      </TextField>
      {selected?.publish_pairs_at && <Typography>Публикация пар: {new Date(selected.publish_pairs_at).toLocaleString('ru-RU')}</Typography>}
      {selected && !selected.publish_pairs_at && hasRole('hr','admin') && <TextField type="datetime-local" label="Опубликовать пары программы" required={selected.status==='draft'}
        slotProps={{inputLabel:{shrink:true}}} value={publishAt} onChange={e=>setPublishAt(e.target.value)}
        helperText={selected.status==='active'?'Без даты пара будет назначена сразу.':'Выберите общий срок публикации пар.'}/>}
      {hasRole('hr','admin') && <label><input type="checkbox" checked={withPlan} onChange={e=>setWithPlan(e.target.checked)}/> {draft?.plan_id?'Изменить период ИПР':'Добавить черновик ИПР'}</label>}
      {withPlan && <><TextField label="Начало ИПР" type="date" slotProps={{inputLabel:{shrink:true}}} value={start} onChange={e=>setStart(e.target.value)}/>
        <TextField label="Окончание ИПР" type="date" slotProps={{inputLabel:{shrink:true}}} value={end} onChange={e=>setEnd(e.target.value)}/></>}
    </Stack></DialogContent>
    <DialogActions><Button disabled={assign.isPending} onClick={()=>setOpen(false)}>Отмена</Button>
      <Button variant="contained" disabled={assign.isPending||(withPlan&&(!start||!end||end<start))||(selected?.status==="draft"&&!selected.publish_pairs_at&&!publishAt)||!candidates.data?.some(x=>String(x.employee)===mentor)}
        onClick={()=>assign.mutate()}>{draft?"Сохранить":"Создать пару"}</Button></DialogActions>
  </Dialog>
 </Stack>;
}
