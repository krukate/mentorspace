import { useQuery } from '@tanstack/react-query';
import { apiFetch } from '../api/client';
import { Alert, Box, Button, Card, CardContent, LinearProgress, Stack, Typography } from '@mui/material';
import { Link as RouterLink } from 'react-router-dom';
import { useAuth } from '../app/auth';
import { PageHeading } from '../components/ui';

export function DashboardPage() {
  const { user, hasRole } = useAuth();
  const overview = useQuery({queryKey:['dashboard',user?.id], queryFn:()=>apiFetch<Overview>('/api/v1/dashboard/')});
  const staff = hasRole('hr', 'admin');
  return <Stack spacing={3}>
    <PageHeading title="Главная" />
    <Stack direction="row" flexWrap="wrap" gap={1.5}>
      {hasRole('admin') && <Button component={RouterLink} to="/administration/employees?tab=requests" variant="contained">
        Запросы на создание сотрудников
      </Button>}
      {hasRole('hr') && <Button component={RouterLink} to="/administration/employees" variant="outlined">Сотрудники</Button>}
      {hasRole('manager') && <Button component={RouterLink} to="/plans?scope=reports" variant="contained">
        ИПР подчинённых
      </Button>}
      <Button component={RouterLink} to="/plans?scope=mine" variant="outlined">Мои ИПР</Button>
      <Button component={RouterLink} to="/mentoring/pairs" variant="outlined">{staff ? 'Пары' : 'Наставничество'}</Button>
      <Button component={RouterLink} to="/surveys" variant="outlined">Мои анкеты</Button>
    </Stack>
    {overview.isPending && <LinearProgress aria-label="Загрузка статистики"/>}
    {overview.isError && <Alert severity="error" action={<Button onClick={()=>void overview.refetch()}>Повторить</Button>}>Не удалось загрузить статистику</Alert>}
    {overview.data && <OverviewCards data={overview.data} mentor={hasRole('mentor')} manager={hasRole('manager')}/>}
  </Stack>;
}

type Person = {id:number; name:string; tasks:number; plans:{id:number; progress:number}[]};
type EventItem = {id:number; title:string; date:string};
type Overview = {personal:Person|null; manager:string|null; mentors:string[]; mentees:Person[]; team:Person[];
  load:{id:number;name:string;count:number;capacity:number|null}[]; sessions:EventItem[]; activities:EventItem[]};

function PlanProgress({person}:{person:Person}) {
  return <Stack spacing={1}>{person.plans.length ? person.plans.map(plan=><Box key={plan.id}>
    <Typography variant="body2">ИПР №{plan.id} · {plan.progress}%</Typography>
    <LinearProgress variant="determinate" value={plan.progress} aria-label={`Выполнение ИПР №${plan.id}`}/>
  </Box>) : <Typography color="text.secondary">Нет действующего ИПР</Typography>}</Stack>;
}

function People({title,people}:{title:string;people:Person[]}) {
  return <Card><CardContent><Stack spacing={2}>
    <Typography variant="h6">{title} · {people.length}</Typography>
    {people.map(person=><Box key={person.id}>
      <Typography fontWeight={650}>{person.name}</Typography>
      <Typography variant="body2">Активные задачи · {person.tasks}</Typography>
      <PlanProgress person={person}/>
    </Box>)}
  </Stack></CardContent></Card>;
}

function OverviewCards({data,mentor,manager}:{data:Overview;mentor:boolean;manager:boolean}) {
  if (!data.personal) return null;
  const events = [...data.sessions.map(e=>({...e,kind:'Встреча'})), ...data.activities.map(e=>({...e,kind:'Мероприятие ИПР'}))]
    .sort((a,b)=>a.date.localeCompare(b.date)).slice(0,5);
  return <Box sx={{display:'grid',gridTemplateColumns:{xs:'1fr',md:'repeat(2,minmax(0,1fr))'},gap:2}}>
    <Card><CardContent><Stack spacing={1.5}>
      <Typography variant="h6">Мои задачи и ИПР</Typography>
      <Typography>Активные задачи · <strong>{data.personal.tasks}</strong></Typography>
      <PlanProgress person={data.personal}/>
      <Typography variant="body2">Наставник · {data.mentors.join(', ')||'Не назначен'}</Typography>
      <Typography variant="body2">Руководитель · {data.manager||'Не назначен'}</Typography>
    </Stack></CardContent></Card>
    <Card><CardContent><Stack spacing={1.5}><Typography variant="h6">Ближайшие мероприятия</Typography>
      {!events.length && <Typography color="text.secondary">Предстоящих мероприятий нет</Typography>}
      {events.map(e=><Box key={e.kind+e.id}><Typography>{e.title}</Typography><Typography variant="body2" color="text.secondary">
        {e.kind} · {e.kind==='Встреча'?new Date(e.date).toLocaleString('ru-RU'):new Date(e.date+'T00:00:00').toLocaleDateString('ru-RU')}
      </Typography></Box>)}
    </Stack></CardContent></Card>
    {(mentor || data.mentees.length>0) && <People title="Мои наставляемые" people={data.mentees}/>}
    {manager && <><Card><CardContent><Stack spacing={1.5}><Typography variant="h6">Загрузка моих наставников</Typography>
      {!data.load.length && <Typography color="text.secondary">В подчинении нет наставников</Typography>}
      {data.load.map(p=><Box key={p.id}><Typography>{p.name}</Typography><Typography variant="body2">Наставляемых · {p.count}{p.capacity!=null && ` из ${p.capacity} мест`}</Typography></Box>)}
    </Stack></CardContent></Card><People title="Наставляемые в моём подчинении" people={data.team}/></>}
  </Box>;
}
