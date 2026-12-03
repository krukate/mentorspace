import { Box, Tab, Tabs } from '@mui/material';
import { Link as RouterLink, useLocation } from 'react-router-dom';
import type { Role } from '../api/auth';
import { useAuth } from '../app/auth';

type Section = { title: string; path: string; roles?: Role[] };
const sections: { prefix: string; items: Section[] }[] = [
  { prefix: '/mentoring', items: [
    { title: 'Пары', path: '/mentoring/pairs' },
    { title: 'Программы', path: '/mentoring/programs', roles: ['hr', 'admin'] },
  ] },
  { prefix: '/administration', items: [
    { title: 'Сотрудники', path: '/administration/employees', roles: ['hr', 'admin'] },
    { title: 'Журнал', path: '/administration/audit', roles: ['hr', 'admin'] },
  ] },
  { prefix: '/surveys', items: [
    { title: 'Мои анкеты', path: '/surveys' },
    { title: 'Назначения', path: '/surveys/assignments', roles: ['hr', 'admin','mentor'] },
    { title: 'Шаблоны', path: '/surveys/admin', roles: ['hr', 'admin','mentor'] },
  ] },
];

export function ModuleNavigation() {
  const { pathname } = useLocation();
  const { hasRole } = useAuth();
  const section = sections.find(group => pathname === group.prefix || pathname.startsWith(group.prefix + '/'));
  const items = section?.items.filter(item => !item.roles || hasRole(...item.roles)) ?? [];
  if (items.length < 2) return null;
  const selected = items.find(item => item.path === pathname)
    ?? items.find(item => item.path !== section?.prefix && pathname.startsWith(item.path + '/'));
  return <Box sx={{ mb: 3, p:.6, width:'fit-content', maxWidth:'100%', border:'1px solid', borderColor:'divider', borderRadius:3, bgcolor:'background.paper' }}>
    <Tabs value={selected?.path ?? false} variant="scrollable" scrollButtons="auto" aria-label="Навигация по разделу"
      sx={{ minHeight: 42, '& .MuiTabs-indicator':{display:'none'}, '& .MuiTab-root': { minHeight: 42, borderRadius:2.3, textTransform:'none', fontWeight:650 }, '& .Mui-selected':{bgcolor:'action.selected'} }}>
      {items.map(item => <Tab key={item.path} value={item.path} label={item.title} component={RouterLink} to={item.path} />)}
    </Tabs>
  </Box>;
}
