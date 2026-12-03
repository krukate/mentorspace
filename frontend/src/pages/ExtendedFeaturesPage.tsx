import { Button, Stack } from '@mui/material';
import { Link } from 'react-router-dom';
import { useAuth } from '../app/auth';
import { PageHeading } from '../components/ui';

export function ExtendedFeaturesPage() {
  const { hasRole } = useAuth();
  return <Stack spacing={2} alignItems="start">
    <PageHeading title="Дополнительные функции" />
    <Button component={Link} to="/plans/tasks">Мероприятия, за которые я отвечаю</Button>
    <Button component={Link} to="/profile/competencies">Компетенции и оценки</Button>
    <Button component={Link} to="/mentoring/tasks">История заданий наставничества</Button>
    <Button component={Link} to="/mentoring/sessions">Встречи наставничества</Button>
    {hasRole('hr', 'admin', 'mentor') && <Button component={Link} to="/mentoring/mentors">Профили наставников</Button>}
    {hasRole('mentor', 'hr', 'admin') && <Button component={Link} to="/mentoring/reports">Отчёт по наставничеству и CSV</Button>}
    {hasRole('mentor') && !hasRole('hr', 'admin') && <>
      <Button component={Link} to="/surveys/assignments">Назначения анкет наставником</Button>
      <Button component={Link} to="/surveys/admin">Шаблоны анкет</Button>
    </>}
    <Button component={Link} to="/surveys/comparison">Сравнение диагностики</Button>
  </Stack>;
}
