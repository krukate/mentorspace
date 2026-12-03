import { EmployeeAvatar } from '../components/EmployeeAvatar';
import { useEffect, useState } from 'react';
import { Alert,  Box, Button, Card, CardContent, Grid, Skeleton, Stack, Typography } from '@mui/material';
import { Link as RouterLink, useParams } from 'react-router-dom';
import { employee, type EmployeeInfo } from '../api/auth';
import { PageHeading } from '../components/ui';

export function EmployeePage(){
 const {id}=useParams();const [data,setData]=useState<EmployeeInfo|null>(null),[error,setError]=useState('');
 useEffect(()=>{let active=true;const numericId=Number(id);if(!Number.isInteger(numericId)||numericId<1){setError('Некорректный идентификатор');return}setError('');setData(null);employee(numericId).then(result=>{if(active)setData(result)}).catch(()=>{if(active)setError('Карточка недоступна или не найдена.')});return()=>{active=false}},[id]);
 return <Stack spacing={3}><PageHeading title="Карточка сотрудника" description="Сведения о сотруднике организации" action={<Button component={RouterLink} to="/dashboard" variant="outlined">На главную</Button>}/>{error?<Alert severity="warning">{error}</Alert>:!data?<Skeleton variant="rounded" height={250}/>:<Card><CardContent><Stack direction="row" alignItems="center" gap={2.5} sx={{mb:3}}><EmployeeAvatar employeeId={data.id} sx={{width:65,height:65,bgcolor:'action.selected',color:'primary.main',fontSize:26}}>{data.full_name.charAt(0)}</EmployeeAvatar><Box><Typography variant="h5">{data.full_name}</Typography><Typography color="text.secondary" variant="body2">Идентификатор сотрудника: {data.id}</Typography></Box></Stack><Grid container spacing={2}>{[['Подразделение',data.department],['Должность',data.position],['Руководитель',data.manager]].map(([label,value])=><Grid key={label} size={{xs:12,sm:4}}><Box sx={{bgcolor:'action.hover',borderRadius:2,p:2}}><Typography color="text.secondary" variant="body2">{label}</Typography><Typography sx={{mt:1}} fontWeight={650}>{value==null?'Не назначено':`№${value}`}</Typography></Box></Grid>)}</Grid></CardContent></Card>}</Stack>
}
