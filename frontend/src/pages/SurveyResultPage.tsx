import { useEffect, useState } from 'react';
import { Alert, Button, Card, CardContent, CircularProgress, Stack, Typography } from '@mui/material';
import { Link as RouterLink,useLocation,useParams } from 'react-router-dom';
import { getResponse, readableError, type SurveyResponse } from '../features/surveys/api';
export function SurveyResultPage(){
 const {id}=useParams(),location=useLocation();const [response,setResponse]=useState<SurveyResponse|null>(null),[loading,setLoading]=useState(true),[error,setError]=useState('');
 useEffect(()=>{let active=true;getResponse(Number(id)).then(r=>{if(active)setResponse(r)}).catch(e=>{if(active)setError(readableError(e))}).finally(()=>{if(active)setLoading(false)});return()=>{active=false}},[id]);
 return <Stack gap={3} sx={{maxWidth:850}}><Button component={RouterLink} to="/surveys" sx={{alignSelf:'start'}}>Все анкеты</Button><Typography variant="h4">{response?.template_title ?? 'Результат анкеты'}</Typography>
 {Boolean(location.state?.submitted)&&<Alert severity="success">Анкета успешно отправлена. Ответы сохранены.</Alert>}{error&&<Alert severity="error">{error}</Alert>}{loading&&<CircularProgress/>}
 {response&&<><Typography color="text.secondary">{response.feedback_role ? 'Обратная связь' : response.phase==='baseline'?'Первичная':'Повторная'} · {new Date(response.submitted_at).toLocaleString('ru-RU')} · {response.respondent_name}</Typography>{response.answers.map((a,i)=><Card variant="outlined" key={a.question}><CardContent><Stack gap={1}><Typography fontWeight={650}>{i+1}. {a.question_text}</Typography><Typography>{a.text_answer??a.numeric_answer}</Typography></Stack></CardContent></Card>)}</>}
 </Stack>
}
