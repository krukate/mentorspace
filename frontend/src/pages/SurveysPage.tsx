import { useEffect, useState } from 'react';
import { Alert, Box, Button, Card, CardContent, Chip, CircularProgress, Stack, Typography } from '@mui/material';
import { Link as RouterLink, useLocation } from 'react-router-dom';
import { listAssignments, listResponses, readableError, type Assignment, type SurveyResponse } from '../features/surveys/api';
import { useAuth } from '../app/auth';

export function SurveysPage(){
 const {user,hasRole}=useAuth();
 const [assignments,setAssignments]=useState<Assignment[]>([]);
 const [responses,setResponses]=useState<SurveyResponse[]>([]);
 const [loading,setLoading]=useState(true),[error,setError]=useState('');
 const location=useLocation();
 const canAssign=hasRole('hr','admin','mentor');
 useEffect(()=>{let active=true;Promise.all([listAssignments(),listResponses()]).then(([a,r])=>{if(active){setAssignments(a);setResponses(r)}}).catch(e=>{if(active)setError(readableError(e))}).finally(()=>{if(active)setLoading(false)});return()=>{active=false}},[]);
 const incoming=assignments.filter(a=>a.respondent===user?.employee_id&&a.status==='pending');
 const canFill=(a:Assignment)=>{
  const now=Date.now();
  return (!a.starts_at||now>=new Date(a.starts_at).getTime())&&(!a.due_at||now<=new Date(a.due_at).getTime());
 };
 const periodLabel=(a:Assignment)=>`Период: ${a.starts_at?new Date(a.starts_at).toLocaleDateString('ru-RU'):'не ограничен'} — ${a.due_at?new Date(a.due_at).toLocaleDateString('ru-RU'):'не ограничен'}`;
 return <Stack spacing={3}>
 <Stack direction={{xs:'column',sm:'row'}} justifyContent="space-between" gap={2} alignItems={{sm:'center'}}><Box><Typography variant="h4" fontWeight={750}>Анкетирование</Typography></Box>{canAssign&&<Stack direction="row" gap={1}><Button variant="contained" component={RouterLink} to="/surveys/assignments">Назначить анкету</Button></Stack>}</Stack>
 {location.state?.submitted && <Alert severity="success">Анкета отправлена наставнику.</Alert>}
 {loading&&<CircularProgress/>}{error&&<Alert severity="error">{error}</Alert>}
 {!loading&&<><Typography variant="h6">Ожидают заполнения ({incoming.length})</Typography>
 {!incoming.length?<Alert severity="info">Новых анкет нет. После заполнения анкета исчезает из этого раздела.</Alert>:<Box sx={{display:'grid',gridTemplateColumns:{xs:'1fr',md:'repeat(2,minmax(0,1fr))'},gap:2}}>{incoming.map(a=><Card key={a.id} variant="outlined"><CardContent><Stack gap={1.5}><Typography variant="h6">{a.template_title}</Typography><Stack direction="row" gap={1}><Chip size="small" label={a.feedback_role ? 'Обратная связь' : a.phase==='baseline'?'Первичная диагностика':'Повторная диагностика'}/><Chip size="small" color="warning" label="Ожидает"/></Stack><Typography color="text.secondary" variant="body2">Назначил сотрудник №{a.assigned_by} · {periodLabel(a)}</Typography>
 <Button variant="contained" disabled={!canFill(a)} component={RouterLink} to={`/surveys/${a.template}/fill?assignment_id=${a.id}`}>{canFill(a)?'Заполнить':a.starts_at&&Date.now()<new Date(a.starts_at).getTime()?'Ожидает начала периода':'Период завершён'}</Button></Stack></CardContent></Card>)}</Box>}
 <Stack direction={{xs:'column',sm:'row'}} justifyContent="space-between" gap={1}><Typography variant="h6">История результатов</Typography></Stack>
 {!responses.length?<Alert severity="info">Доступных результатов пока нет.</Alert>:<Stack gap={1}>{responses.map(r=><Card key={r.id} variant="outlined"><CardContent><Stack direction={{xs:'column',sm:'row'}} alignItems={{sm:'center'}} justifyContent="space-between" gap={1}><Box><Typography fontWeight={650}>{r.template_title}{!r.feedback_role && (r.phase==='baseline'?' · Первичная':' · Повторная')}</Typography><Typography variant="body2" color="text.secondary">{new Date(r.submitted_at).toLocaleString('ru-RU')} · Сотрудник №{r.respondent}</Typography></Box><Button component={RouterLink} to={`/surveys/results/${r.id}`}>Посмотреть ответы</Button></Stack></CardContent></Card>)}</Stack>}
 </>}
 </Stack>;
}
