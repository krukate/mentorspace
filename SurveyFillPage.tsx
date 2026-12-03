import { useEffect, useState } from 'react';
import { Alert, Box, Button, Card, CardContent, CircularProgress, FormControl, FormControlLabel, FormLabel, Radio, RadioGroup, Stack, TextField, Typography } from '@mui/material';
import { Link as RouterLink, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { getTemplate, getQuestions, listAssignments, readableError, submitSurvey, type Assignment, type Question, type Template } from '../features/surveys/api';

export function SurveyFillPage(){
 const {id}=useParams();
 const [query]=useSearchParams();
 const templateId=Number(id);
 const assignmentId=Number(query.get('assignment_id'));
 return <SurveyForm key={`${templateId}:${assignmentId}`} templateId={templateId} assignmentId={assignmentId}/>;
}

function SurveyForm({templateId,assignmentId}:{templateId:number;assignmentId:number}){
 const navigate=useNavigate();const [assignment,setAssignment]=useState<Assignment|null>(null);const phase=assignment?.phase??'baseline';
 const [template,setTemplate]=useState<Template|null>(null),[questions,setQuestions]=useState<Question[]>([]),[values,setValues]=useState<Record<number,string>>({});

 const [loading,setLoading]=useState(true),[saving,setSaving]=useState(false),[error,setError]=useState('');
 const now=Date.now();
 const insidePeriod=!!assignment&&(!assignment.starts_at||now>=new Date(assignment.starts_at).getTime())&&(!assignment.due_at||now<=new Date(assignment.due_at).getTime());
 useEffect(()=>{let active=true;Promise.all([getTemplate(templateId),getQuestions(templateId),listAssignments()]).then(([t,q,a])=>{if(active){setTemplate(t);setQuestions(q);setAssignment(a.find(v=>v.id===assignmentId&&v.template===templateId&&v.status==='pending')??null)}}).catch(e=>{if(active)setError(readableError(e))}).finally(()=>{if(active)setLoading(false)});return()=>{active=false}},[templateId,assignmentId]);
 async function send(){
  setError('');if(questions.some(q=>values[q.id]===undefined||!values[q.id].trim())){setError('Пожалуйста, ответьте на все вопросы');return}
  if(!assignment||!insidePeriod){setError('Нет действующего назначения или период заполнения закрыт');return}
  setSaving(true);
  try {const r=await submitSurvey({assignment:assignment.id,template:templateId,phase,program:assignment.program,pair:assignment.pair,answers:questions.map(q=>({question:q.id,...(q.answer_type==='text'?{text_answer:values[q.id]}:{numeric_answer:Number(values[q.id])})}))});navigate("id" in r ? `/surveys/results/${r.id}` : "/surveys",{replace:true,state:{submitted:true}})}catch(e){setError(readableError(e))}finally{setSaving(false)}
 }
 return <Stack gap={3} sx={{maxWidth:850}}><Button component={RouterLink} to="/surveys" sx={{alignSelf:'start'}}>Назад к анкетам</Button>
 {loading&&<CircularProgress/>}{error&&<Alert severity="error">{error}</Alert>}
 {template&&<><Box><Typography variant="h4" fontWeight={750}>{template.title}</Typography><Typography color="primary" fontWeight={650}>{template.feedback_role ? 'Обратная связь' : phase==='followup'?'Повторная диагностика':'Первичная диагностика'}</Typography>{!template.feedback_role && <Typography color="text.secondary">{template.purpose}</Typography>}</Box>
 {!assignment&&<Alert severity="warning">Эта анкета не назначена вам или уже завершена. Для повторной диагностики HR или наставник должен создать новое назначение.</Alert>}
 {assignment&&<Alert severity="info">Анкету назначил(а) {assignment.assigned_by_name}. После отправки она исчезнет из входящих. Программа: {assignment.program??'—'}, пара: {assignment.pair??'—'}.</Alert>}
 {assignment&&!insidePeriod&&<Alert severity="warning">Заполнение недоступно: период ещё не начался или уже завершился.</Alert>}
 {insidePeriod&&questions.map((q,i)=><Card variant="outlined" key={q.id}><CardContent><Stack gap={2}>
  <Typography fontWeight={650}>{i+1}. {q.question_text} *</Typography>
  {q.answer_type==='scale'?<FormControl required><FormLabel>Выберите одно значение от {q.scale_min} до {q.scale_max}</FormLabel><RadioGroup row value={values[q.id]??''} onChange={e=>setValues(v=>({...v,[q.id]:e.target.value}))}>{Array.from({length:(q.scale_max??0)-(q.scale_min??0)+1},(_,j)=>(q.scale_min??0)+j).map(x=><FormControlLabel key={x} value={String(x)} control={<Radio/>} label={String(x)}/>)}</RadioGroup></FormControl>:q.answer_type==='numeric'?<TextField type="number" required label="Числовой ответ" value={values[q.id]??''} onChange={e=>setValues(v=>({...v,[q.id]:e.target.value}))} inputProps={{step:'0.01'}}/>:<TextField required label="Ваш ответ" multiline minRows={3} value={values[q.id]??''} onChange={e=>setValues(v=>({...v,[q.id]:e.target.value}))}/>}
 </Stack></CardContent></Card>)}
 <Button variant="contained" size="large" onClick={send} disabled={saving||!insidePeriod||!template.is_active||questions.length===0}>{saving?'Сохранение…':'Отправить анкету'}</Button>
 </>}
 </Stack>
}
