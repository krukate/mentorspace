import { apiFetch } from '../api/client';
import { EmployeeAvatar, refreshAvatar } from '../components/EmployeeAvatar';
import { useEffect, useState, type FormEvent } from 'react';
import { Alert,  Box, Button, Card, CardContent, Chip, CircularProgress, Grid, Stack, TextField, Typography } from '@mui/material';
import { employee, changePassword, csrf, type EmployeeInfo, type Role } from '../api/auth';
import { useAuth } from '../app/auth';
import { PageHeading, SectionCard } from '../components/ui';

import { MentorSettings } from '../features/mentoring/MentorSettings';

const roleNames:Record<Role,string>={employee:'Сотрудник',mentor:'Наставник',manager:'Руководитель',hr:'HR-специалист',admin:'Администратор'};
export function ProfilePage() {
  const {user,hasRole}=useAuth();
  const [record,setRecord]=useState<EmployeeInfo|null>(null),[recordBusy,setRecordBusy]=useState(true);
  const [oldPassword,setOldPassword]=useState(''),[newPassword,setNewPassword]=useState('');
  const [message,setMessage]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState(false);
  useEffect(()=>{let active=true;if(user?.employee_id){employee(user.employee_id).then(result=>{if(active)setRecord(result)}).catch(()=>{if(active)setError('Не удалось получить карточку сотрудника.')}).finally(()=>{if(active)setRecordBusy(false)})}else setRecordBusy(false);return()=>{active=false}},[user?.employee_id]);
  async function change(event:FormEvent){event.preventDefault();setBusy(true);setMessage('');setError('');try{await csrf();await changePassword(oldPassword,newPassword);setMessage('Пароль успешно изменён');setOldPassword('');setNewPassword('')}catch{setError('Не удалось изменить пароль. Проверьте текущий и новый пароли.')}finally{setBusy(false)}}
  const [photoBusy, setPhotoBusy] = useState(false);
  const [photoError, setPhotoError] = useState('');
  async function upload(file?: File) {
    if (!file || !user?.employee_id) return;
    setPhotoError('');
    if (file.size > 5 * 1024 * 1024) { setPhotoError('Выберите файл до 5 МБ.'); return; }
    setPhotoBusy(true);
    const body = new FormData();
    body.append('avatar', file);
    try {
      await apiFetch(`/api/v1/employees/${user.employee_id}/avatar/`, { method: 'POST', body });
      refreshAvatar(user.employee_id);
    } catch { setPhotoError('Не удалось загрузить фото. Выберите JPG, PNG или WebP до 5 МБ.'); }
    finally { setPhotoBusy(false); }
  }
  return <Stack spacing={3}>
   <PageHeading title="Мой профиль" />
   <Card><CardContent><Stack direction={{xs:'column',sm:'row'}} alignItems={{sm:'center'}} gap={3}><EmployeeAvatar employeeId={user?.employee_id} sx={{width:76,height:76,bgcolor:'action.selected',color:'primary.main',fontSize:30,fontWeight:750}}>{(record?.full_name||user?.email||'С').charAt(0).toUpperCase()}</EmployeeAvatar>{user?.employee_id && <Button component="label" disabled={photoBusy}>
    {photoBusy ? 'Загрузка…' : 'Изменить фото'}<input hidden type="file" accept="image/jpeg,image/png,image/webp" onChange={e => { void upload(e.target.files?.[0]); e.target.value = ''; }}/>
   </Button>}{photoError && <Alert severity="error">{photoError}</Alert>}<Box flex={1}><Typography variant="h5">{record?.full_name||(recordBusy?'Загрузка…':'Профиль сотрудника')}</Typography><Typography color="text.secondary">{user?.email}</Typography><Stack direction="row" gap={1} flexWrap="wrap" sx={{mt:1.5}}>{user?.roles.map(r=><Chip size="small" variant="outlined" color={r==='admin'?'primary':'default'} key={r} label={roleNames[r]||r}/>)}</Stack></Box></Stack></CardContent></Card>
   <Grid container spacing={2}><Grid size={{xs:12,md:6}}><SectionCard title="Информация о сотруднике" subtitle="Данные из кадрового профиля"><Stack gap={2}>{[['Сотрудник',record?.full_name],['Подразделение',record?.department==null?'Не назначено':`№${record.department}`],['Должность',record?.position==null?'Не назначена':`№${record.position}`],['Руководитель',record?.manager==null?'Не назначен':`№${record.manager}`]].map(([label,value])=><Stack key={label} direction="row" justifyContent="space-between" gap={2} sx={{borderBottom:'1px solid',borderColor:'divider',pb:1.5}}><Typography color="text.secondary" variant="body2">{label}</Typography><Typography fontWeight={650} variant="body2" textAlign="right">{value||'—'}</Typography></Stack>)}</Stack></SectionCard></Grid>
    <Grid size={{xs:12,md:6}}><SectionCard title="Безопасность аккаунта" subtitle="Изменение пароля для входа"><Box component="form" onSubmit={change} sx={{display:'grid',gap:2}}>{message&&<Alert severity="success">{message}</Alert>}{error&&<Alert severity="error">{error}</Alert>}<TextField type="password" autoComplete="current-password" label="Текущий пароль" value={oldPassword} onChange={e=>setOldPassword(e.target.value)} required fullWidth/><TextField type="password" autoComplete="new-password" label="Новый пароль" value={newPassword} onChange={e=>setNewPassword(e.target.value)} required fullWidth/><Button type="submit" variant="contained" disabled={busy} sx={{justifySelf:'start'}}>{busy?<CircularProgress size={22} color="inherit"/>:'Сменить пароль'}</Button></Box></SectionCard></Grid></Grid>
   {hasRole('mentor') && <MentorSettings />}
  </Stack>;
}
