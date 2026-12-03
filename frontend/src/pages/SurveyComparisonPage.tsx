import { useEffect, useMemo, useState } from 'react';
import { Alert, Box, Button, Card, CardContent, CircularProgress, MenuItem, Stack, Table, TableBody, TableCell, TableHead, TableRow, TextField, Typography } from '@mui/material';
import { Link as RouterLink, useSearchParams } from 'react-router-dom';
import { getComparison, listResponses, listTemplates, readableError, type Comparison, type SurveyResponse, type Template } from '../features/surveys/api';
import { useAuth } from '../app/auth';

export function SurveyComparisonPage(){
 const {user,hasRole}=useAuth();const [params,setParams]=useSearchParams();
 const [templates,setTemplates]=useState<Template[]>([]),[responses,setResponses]=useState<SurveyResponse[]>([]);
 const [employee,setEmployee]=useState(''),[template,setTemplate]=useState(params.get('template_id')??''),[program,setProgram]=useState(''),[pair,setPair]=useState('');
 const [data,setData]=useState<Comparison|null>(null),[error,setError]=useState(''),[loading,setLoading]=useState(false),[busy,setBusy]=useState(true);
 const admin=hasRole('hr','admin','manager','mentor');
 useEffect(()=>{let active=true;Promise.all([listTemplates(),listResponses()]).then(([t,r])=>{if(!active)return;setTemplates(t);setResponses(r);const own=user?.employee_id;setEmployee(String(r.some(row=>row.respondent===own)?own:r[0]?.respondent??''));}).catch(e=>{if(active)setError(readableError(e))}).finally(()=>{if(active)setBusy(false)});return()=>{active=false}},[user]);
 const people=[...new Map(responses.map(row=>[row.respondent,row.respondent_name])).entries()];
 const selected=useMemo(()=>responses.filter(r=>String(r.respondent)===employee&&String(r.template)===template),[responses,employee,template]);
 const contexts=useMemo(()=>{const seen=new Set<string>();return selected.filter(r=>{const key=`${r.program??''}/${r.pair??''}`;if(seen.has(key))return false;seen.add(key);return true})},[selected]);
 async function load(){if(!employee||!template){setError('Выберите сотрудника и анкету');return}setLoading(true);setError('');setData(null);try{const result=await getComparison({employee_id:Number(employee),template_id:Number(template),...(program?{program_id:Number(program)}:{}),...(pair?{pair_id:Number(pair)}:{})});setData(result);setParams({template_id:template})}catch(e){setError(readableError(e))}finally{setLoading(false)}}
 const selectedContext=selected.filter(r=>String(r.program??'')===program&&String(r.pair??'')===pair);
 const largest=Math.max(1,...(data?.numeric??[]).flatMap(v=>[Math.abs(Number(v.baseline)),Math.abs(Number(v.followup))]));
 return <Stack gap={3}>
  <Button component={RouterLink} to="/surveys" sx={{alignSelf:'start'}}>Все анкеты</Button>
  <Box><Typography variant="h4" fontWeight={750}>Сравнение диагностики</Typography><Typography color="text.secondary">Числовая динамика не является автоматической оценкой улучшения компетенций.</Typography></Box>
  {busy&&<CircularProgress/>}
  <Card variant="outlined"><CardContent><Stack gap={2}>
   <Stack direction={{xs:'column',md:'row'}} gap={2}>
    {admin?<TextField label="Сотрудник" select fullWidth value={employee} onChange={e=>{setEmployee(e.target.value);setProgram('');setPair('');}}>{people.map(([id,name])=><MenuItem value={String(id)} key={id}>{name}</MenuItem>)}</TextField>:null}
    <TextField label="Анкета" select fullWidth value={template} onChange={e=>{setTemplate(e.target.value);setProgram('');setPair('');}}>{templates.map(t=><MenuItem value={String(t.id)} key={t.id}>{t.title}</MenuItem>)}</TextField>
   </Stack>
   <TextField label="Контекст диагностики" select fullWidth value={`${program}/${pair}`} onChange={e=>{const [pr,pa]=e.target.value.split('/');setProgram(pr);setPair(pa)}}>
    <MenuItem value="/">Без программы и пары</MenuItem>
    {contexts.filter(r=>r.program!==null||r.pair!==null).map(r=><MenuItem key={`${r.program??''}/${r.pair??''}`} value={`${r.program??''}/${r.pair??''}`}>{[r.program_title,r.pair_label].filter(Boolean).join(' / ')}</MenuItem>)}
   </TextField>
   <Button variant="contained" disabled={loading||!employee||!template} onClick={load}>{loading?'Сравнение…':'Показать сравнение'}</Button>
   <Typography variant="body2" color="text.secondary">В выбранном контексте первичных измерений: {selectedContext.filter(r=>r.phase==='baseline').length}; повторных: {selectedContext.filter(r=>r.phase==='followup').length}.</Typography>
  </Stack></CardContent></Card>
  {error&&<Alert severity="error">{error}</Alert>}
  {data&&data.status!=='ready'&&<Alert severity="info">{data.status==='missing_baseline'?'Нет первичной диагностики в выбранном контексте.':'Нет повторной диагностики в выбранном контексте.'}</Alert>}
  {data?.status==='ready'&&<>
   <Alert severity="info">Сравниваются самая ранняя первичная (№{data.baseline_id}) и последняя повторная диагностика (№{data.followup_id}). Результаты сохранены отдельно; увеличение значения не всегда означает улучшение.</Alert>
   <Typography variant="h6">Числовые показатели ({data.numeric_count})</Typography>
   {data.average_delta!==null&&<Typography>Среднее исходное: {data.average_baseline}; повторное: {data.average_followup}; изменение: {data.average_delta}. Среднее рассчитано только для вопросов с одинаковыми шкалами.</Typography>}
   {!data.numeric.length?<Alert severity="info">Сопоставимых числовых вопросов нет.</Alert>:<Card variant="outlined"><CardContent><Box sx={{overflowX:'auto'}}><Table size="small"><TableHead><TableRow><TableCell>Вопрос</TableCell><TableCell>Первичная</TableCell><TableCell>Повторная</TableCell><TableCell>Изменение</TableCell></TableRow></TableHead><TableBody>{data.numeric.map(q=><TableRow key={q.question_id}><TableCell>{q.question_text}</TableCell><TableCell>{q.baseline}</TableCell><TableCell>{q.followup}</TableCell><TableCell>{Number(q.delta)>0?'+':''}{q.delta} ({q.direction==='increase'?'рост значения':q.direction==='decrease'?'снижение значения':'без изменения'})</TableCell></TableRow>)}</TableBody></Table></Box></CardContent></Card>}
   {data.numeric.map(q=><Card key={q.question_id} variant="outlined"><CardContent><Typography fontWeight={650} mb={1}>{q.question_text}</Typography>{([{name:'Первичная',value:Number(q.baseline)},{name:'Повторная',value:Number(q.followup)}]).map(x=><Stack key={x.name} direction="row" alignItems="center" gap={1} mb={1}><Typography sx={{width:100}} variant="body2">{x.name}</Typography><Box sx={{flex:1,height:14,bgcolor:'action.hover',borderRadius:2,overflow:'hidden'}}><Box sx={{width:`${Math.abs(x.value)/largest*100}%`,height:'100%',bgcolor:x.name==='Первичная'?'text.disabled':'primary.main'}}/></Box><Typography sx={{minWidth:55}}>{x.value}</Typography></Stack>)}</CardContent></Card>)}
   <Typography variant="h6">Текстовые ответы</Typography>{data.text.length?data.text.map(q=><Card key={q.question_id} variant="outlined"><CardContent><Typography fontWeight={650}>{q.question_text}</Typography><Typography color="text.secondary" mt={1}>Первичная диагностика</Typography><Typography sx={{whiteSpace:'pre-wrap'}}>{q.baseline}</Typography><Typography color="text.secondary" mt={1}>Повторная диагностика</Typography><Typography sx={{whiteSpace:'pre-wrap'}}>{q.followup}</Typography></CardContent></Card>):<Alert severity="info">Текстовых вопросов нет.</Alert>}
  </>}
 </Stack>
}
