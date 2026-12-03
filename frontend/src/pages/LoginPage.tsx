import { PasswordField } from '../components/PasswordField';
import { useState, type FormEvent } from 'react';
import { Alert, Box, Button, CircularProgress, Container, Paper, Stack, TextField, Typography } from '@mui/material';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../app/auth';
import { ApiError } from '../api/client';
import { NavigationIcon } from '../components/NavigationIcon';

export function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate(); const location = useLocation();
  const [email, setEmail] = useState(''); const [password, setPassword] = useState('');
  const [error, setError] = useState(''); const [busy, setBusy] = useState(false);
  if (user) return <Navigate to="/dashboard" replace />;
  async function submit(event: FormEvent) {
    event.preventDefault(); setError(''); setBusy(true);
    try {
      await login(email, password);
      const from = (location.state as { from?: string } | null)?.from;
      navigate(from?.startsWith('/') && !from.startsWith('//') ? from : '/dashboard', { replace: true });
    } catch (e) {
      setError(e instanceof ApiError && e.status === 429 ? 'Слишком много попыток входа. Повторите позже.' : 'Не удалось войти. Проверьте данные и подключение.');
    } finally { setBusy(false); }
  }
  return <Box sx={{minHeight:'100vh',display:'grid',gridTemplateColumns:{xs:'1fr',lg:'1fr 1fr'},bgcolor:'background.default'}}>
   <Box sx={{display:{xs:'none',lg:'flex'},bgcolor:'#25201b',color:'#F8F5EE',px:{lg:8,xl:12},py:8,flexDirection:'column',justifyContent:'space-between',position:'relative',overflow:'hidden',backgroundImage:'radial-gradient(circle at 78% 18%, rgba(225,177,156,.2), transparent 31%), radial-gradient(circle at 18% 92%, rgba(69,177,151,.13), transparent 25%)'}}>
     <Stack direction="row" alignItems="center" gap={1.6}><Box sx={{width:48,height:48,bgcolor:'#e1b39f',color:'#25201b',borderRadius:2.8,display:'grid',placeItems:'center',fontWeight:850,fontSize:24,boxShadow:'0 10px 28px rgba(175,90,54,.35)'}}>M</Box><Typography fontFamily='"Bricolage Grotesque", sans-serif' fontSize={22} fontWeight={750}>MentorSpace</Typography></Stack>
     <Box sx={{maxWidth:540,position:'relative',zIndex:1}}><Typography sx={{fontFamily:'"Bricolage Grotesque", "Segoe UI Variable", sans-serif',fontSize:{lg:46,xl:58},fontWeight:720,letterSpacing:'-.05em',lineHeight:1.08}}>Развитие людей.<br/><Box component="span" color="#d8dfce">Сильные команды.</Box></Typography><Typography sx={{mt:3,color:'#c5cbbc',fontSize:18,lineHeight:1.65}}>Единое пространство для индивидуальных планов развития, оценки компетенций и наставничества.</Typography><Stack spacing={2.3} sx={{mt:6}}>{['Индивидуальные планы развития','Наставнические программы и встречи','Прозрачность прогресса и результатов'].map(t=><Stack direction="row" alignItems="center" gap={2} key={t}><Box sx={{display:'grid',placeItems:'center',width:34,height:34,bgcolor:'#40382f',color:'#70D0BA',borderRadius:2.2,border:'1px solid #4a523f'}}><NavigationIcon name="check" fontSize="small"/></Box><Typography color="#E6E4DE">{t}</Typography></Stack>)}</Stack></Box>
     <Typography color="#96a286" variant="body2">Информационная система управления развитием персонала</Typography>
     <Box sx={{position:'absolute',width:520,height:520,border:'1px solid rgba(228,186,168,.16)',borderRadius:'50%',right:-220,bottom:-210,pointerEvents:'none'}}/>
   </Box>
   <Box sx={{display:'grid',placeItems:'center',p:{xs:2,sm:5}}}><Container maxWidth="sm" disableGutters sx={{maxWidth:'450px !important'}}><Box sx={{display:{lg:'none'},mb:6}}><Typography fontFamily='"Bricolage Grotesque", sans-serif' fontWeight={750} color="primary" fontSize={23}>M · MentorSpace</Typography></Box><Paper variant="outlined" sx={{borderRadius:5,p:{xs:3,sm:5},borderColor:'divider',boxShadow:theme => theme.palette.mode==='dark' ? '0 22px 70px rgba(0,0,0,.28)' : '0 22px 70px rgba(71,58,43,.09)'}}><Typography variant="overline" color="primary" fontWeight={800} letterSpacing={1.4}>ЛИЧНЫЙ КАБИНЕТ</Typography><Typography variant="h4" component="h1" sx={{mt:1}}>С возвращением!</Typography><Typography color="text.secondary" sx={{mt:1,mb:4}}>Войдите с помощью корпоративной учётной записи</Typography><Box component="form" onSubmit={submit} sx={{display:'grid',gap:2.5}}>
     {error&&<Alert severity="error">{error}</Alert>}
     <Box>
       <Typography component="label" htmlFor="login-email" variant="body2" sx={{display:'block',mb:1,fontWeight:600}}>Электронная почта</Typography>
       <TextField id="login-email" fullWidth autoComplete="username" type="email" placeholder="name@company.ru" value={email} onChange={e=>setEmail(e.target.value)} required/>
     </Box>
     <Box>
       <Typography component="label" htmlFor="login-password" variant="body2" sx={{display:'block',mb:1,fontWeight:600}}>Пароль</Typography>
       <PasswordField id="login-password" autoComplete="current-password" value={password} onChange={setPassword}/>
     </Box>
     <Button fullWidth type="submit" variant="contained" size="large" sx={{minHeight:48,mt:1}} disabled={busy}>{busy?<CircularProgress size={22} color="inherit"/>:'Войти в систему'}</Button>
   </Box><Typography variant="body2" color="text.secondary" sx={{mt:3}}>Для восстановления доступа обратитесь к администратору системы.</Typography></Paper><Typography variant="caption" color="text.secondary" display="block" textAlign="center" mt={3}>© 2026 MentorSpace · Защищённый корпоративный доступ</Typography></Container></Box>
  </Box>;
}
