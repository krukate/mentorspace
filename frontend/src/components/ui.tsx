import type { ReactNode } from 'react';
import { Box, Card, CardContent, Chip, LinearProgress, Skeleton, Stack, Typography } from '@mui/material';
import { statusRu } from '../features/mentoring/common';

export function PageHeading({title,description,action,eyebrow}:{title:string;description?:string;action?:ReactNode;eyebrow?:string}) {
  return <Stack direction={{xs:'column',sm:'row'}} justifyContent="space-between" alignItems={{sm:'flex-end'}} gap={2} sx={{mb:3.5}}>
    <Box>{eyebrow&&<Typography variant="overline" color="primary" fontWeight={800}>{eyebrow}</Typography>}<Typography component="h1" variant="h4">{title}</Typography>{description&&<Typography color="text.secondary" sx={{mt:.7}}>{description}</Typography>}</Box>{action}
  </Stack>;
}
export function StatCard({title,value,subtitle,progress}:{title:string;value:ReactNode;subtitle?:string;progress?:number}) {
  return <Card sx={{height:'100%'}}><CardContent><Typography color="text.secondary" fontWeight={600} fontSize={13}>{title}</Typography><Typography variant="h4" sx={{my:1.1}}>{value}</Typography>{progress!==undefined&&<LinearProgress variant="determinate" value={Math.min(100,Math.max(0,progress))} sx={{mb:1}}/>}<Typography variant="caption" color="text.secondary">{subtitle||'По доступным вам данным'}</Typography></CardContent></Card>;
}
export function SectionCard({title,subtitle,action,children}:{title:string;subtitle?:string;action?:ReactNode;children:ReactNode}) {return <Card><CardContent><Stack direction="row" justifyContent="space-between" alignItems="center" gap={1} sx={{mb:2.5}}><Box><Typography variant="h6">{title}</Typography>{subtitle&&<Typography variant="body2" color="text.secondary" sx={{mt:.35}}>{subtitle}</Typography>}</Box>{action}</Stack>{children}</CardContent></Card>}
export function EmptyState({title='Пока нет данных',description,action}:{title?:string;description?:string;action?:ReactNode}){return <Box sx={{py:5,px:2,textAlign:'center'}}><Box sx={{width:48,height:48,bgcolor:'action.hover',borderRadius:3,mx:'auto',mb:2,display:'grid',placeItems:'center',fontSize:24,color:'primary.main'}}>○</Box><Typography fontWeight={700}>{title}</Typography>{description&&<Typography color="text.secondary" variant="body2" sx={{mt:1,mb:2}}>{description}</Typography>}{action}</Box>}
export function PageLoading(){return <Stack spacing={2}><Skeleton variant="text" width="42%" height={44}/><Skeleton variant="rounded" height={150}/><Skeleton variant="rounded" height={240}/></Stack>}
export function StatusBadge({status}:{status:string}) {const good=['completed','approved','held','active','accepted'];const bad=['cancelled','rejected','overdue'];const warn=['pending_approval','revision','review'];return <Chip size="small" label={statusRu[status]||({pending_approval:'На согласовании',approved:'Согласован',rejected:'Отклонён'} as Record<string,string>)[status]||status} color={bad.includes(status)?'error':warn.includes(status)?'warning':good.includes(status)?'success':'default'} variant="outlined"/>}
