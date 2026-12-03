import { VioletFinish } from './VioletFinish';

import { EmployeeAvatar } from '../components/EmployeeAvatar';
import { useQuery } from '@tanstack/react-query';
import { apiFetch } from '../api/client';
import { useState } from 'react';
import { AppBar,  Badge, Box, Button, Divider, Drawer, IconButton, List, ListItemButton, ListItemIcon, ListItemText, Menu, MenuItem, Stack, Toolbar, Tooltip, Typography, useMediaQuery, useTheme } from '@mui/material';
import { Link as RouterLink, Outlet, useLocation, useNavigate, matchPath } from 'react-router-dom';
import { useAuth } from '../app/auth';
import { useColorMode } from '../app/providers';
import { Messenger } from './Messenger';
import { NavigationIcon, type IconName } from './NavigationIcon';
import { ModuleNavigation } from './ModuleNavigation';
import type { Role } from '../api/auth';

type NavItem = {path:string;label:string;icon:IconName;roles?:Role[];match?:string};
type NavGroup = {label:string;items:NavItem[]};
const nav:NavGroup[]=[
 {label:'РАБОЧЕЕ ПРОСТРАНСТВО',items:[
  {path:'/dashboard',label:'Главная',icon:'home'},
  {path:'/profile',label:'Мой профиль',icon:'profile',match:'/profile/competencies'},
  {path:'/plans',label:'ИПР',icon:'plan',match:'/plans/:id'},
  {path:'/mentoring/pairs',label:'Наставничество',icon:'mentor',match:'/mentoring/programs/:id'},
  {path:'/surveys',label:'Анкетирование',icon:'list'},
  {path:'/administration/employees',label:'Администрирование',icon:'skill',roles:['hr','admin']},
 ]},
];
const drawerWidth=266;
const narrowWidth=76;
export function AppLayout(){
 const {user,logout,hasRole}=useAuth(); const {mode,toggleMode}=useColorMode(); const location=useLocation(),navigate=useNavigate(),theme=useTheme();
 const notices=useQuery({
   queryKey:['notifications',user?.id,'count'],
   queryFn:()=>apiFetch<{count:number}>('/api/v1/notifications/unread/'),
   enabled:Boolean(user),
   refetchInterval:30000,
 });
 const mobile=useMediaQuery(theme.breakpoints.down('md'));
 const [drawerOpen,setDrawerOpen]=useState(false),[collapsed,setCollapsed]=useState(false),[anchor,setAnchor]=useState<null|HTMLElement>(null),[exitError,setExitError]=useState('');
 const visible=nav.map(g=>({...g,items:g.items.filter(i=>!i.roles||hasRole(...i.roles))})).filter(g=>g.items.length);
 const all=visible.flatMap(g=>g.items);const item=all.find(i=>location.pathname===i.path)||all.find(i=>i.match&&matchPath({path:i.match,end:true},location.pathname))||all.find(i=>location.pathname.startsWith(i.path+'/'));
 const title=item?.label||(location.pathname.startsWith('/employees/')?'Карточка сотрудника':'Рабочее пространство');
 const isActive=(i:NavItem)=>location.pathname===i.path||Boolean(i.match&&matchPath({path:i.match,end:true},location.pathname))||(i.path==='/plans'&&location.pathname.startsWith('/plans/'))||(i.path==='/mentoring/pairs'&&location.pathname.startsWith('/mentoring/'))||(i.path==='/surveys'&&location.pathname.startsWith('/surveys/'))||(i.path==='/profile'&&location.pathname.startsWith('/profile/'))||(i.path==='/administration/employees'&&location.pathname.startsWith('/administration/'));
 async function exit(){setAnchor(null);setExitError('');try{await logout();navigate('/login',{replace:true})}catch{setExitError('Не удалось завершить сеанс. Повторите попытку.')}}
 const sidebar=<Stack sx={{height:'100%',p:1.5,color:'text.primary'}}>
   <Stack direction="row" alignItems="center" gap={1.5} sx={{px:1,py:2.1,mb:1}}>
     <Box sx={{width:42,height:42,flexShrink:0,borderRadius:2.8,display:'grid',placeItems:'center',bgcolor:'#e1b39f',color:'#25201b',fontWeight:850,fontSize:21,boxShadow:'0 8px 22px rgba(196,104,64,.28)'}}>M</Box>
     {(!collapsed||mobile)&&<Box sx={{minWidth:0}}><Typography fontFamily='"Bricolage Grotesque", sans-serif' fontSize={17} lineHeight={1.1} fontWeight={750}>MentorSpace</Typography><Typography fontSize={9.5} letterSpacing={1.25} color="text.secondary" fontWeight={700}>РАЗВИТИЕ И НАСТАВНИЧЕСТВО</Typography></Box>}
   </Stack>
   <Divider sx={{mx:1,mb:1}}/>
   <Box sx={{flex:1,overflowY:'auto',overflowX:'hidden',
     scrollbarWidth:'thin',
     scrollbarColor:theme.palette.mode==='dark'?'#687359 #2c2621':'#c8cebf #f5f6f4',
     '&::-webkit-scrollbar':{width:7},
     '&::-webkit-scrollbar-track':{backgroundColor:theme.palette.mode==='dark'?'#2c2621':'#f5f6f4'},
     '&::-webkit-scrollbar-thumb':{backgroundColor:theme.palette.mode==='dark'?'#687359':'#c8cebf',borderRadius:8}}}>{visible.map(group=><Box key={group.label} sx={{mt:2,mb:1}}>
     {(!collapsed||mobile)&&<Typography sx={{px:2,mb:1,fontSize:10,color:'text.secondary',fontWeight:800,letterSpacing:1.15}}>{group.label}</Typography>}
     <List disablePadding>{group.items.map(i=><Tooltip key={i.path} title={collapsed&&!mobile?i.label:''} placement="right"><ListItemButton component={RouterLink} to={i.path} onClick={()=>setDrawerOpen(false)} selected={isActive(i)} sx={{mb:.55,borderRadius:2.4,minHeight:44,px:1.6,justifyContent:collapsed&&!mobile?'center':'flex-start',color:'text.secondary','&.Mui-selected':{bgcolor:'action.selected',color:'primary.main',fontWeight:750,boxShadow:'inset 3px 0 #e1b39f'},'&.Mui-selected:hover':{bgcolor:'action.selected'},'&:hover':{bgcolor:'action.hover',color:'text.primary'}}}><ListItemIcon sx={{minWidth:collapsed&&!mobile?0:38,color:'inherit'}}><NavigationIcon name={i.icon} fontSize="small"/></ListItemIcon>{(!collapsed||mobile)&&<ListItemText primary={i.label} primaryTypographyProps={{fontSize:13.5,fontWeight:isActive(i)?750:560,whiteSpace:'nowrap'}}/>}</ListItemButton></Tooltip>)}</List>
   </Box>)}</Box>
   {!mobile&&<Box sx={{display:'flex',justifyContent:'flex-end',pt:1}}>
     <Tooltip title={collapsed?'Развернуть меню':'Свернуть меню'}>
       <IconButton size="small" onClick={()=>setCollapsed(v=>!v)}
         aria-label={collapsed?'Развернуть меню':'Свернуть меню'}
         sx={{width:30,height:30}}>
         <NavigationIcon name="collapse" sx={{fontSize:18,transform:collapsed?'rotate(180deg)':'none'}}/>
       </IconButton>
     </Tooltip>
   </Box>}
 </Stack>;
 const desktopWidth=collapsed?narrowWidth:drawerWidth;
 return <Box sx={{display:'flex',minHeight:'100vh',bgcolor:'background.default'}}>
   <Drawer variant={mobile?'temporary':'permanent'} open={mobile?drawerOpen:true} onClose={()=>setDrawerOpen(false)} ModalProps={{keepMounted:true}} sx={{width:mobile?0:desktopWidth,flexShrink:0,'& .MuiDrawer-paper':{width:mobile?drawerWidth:desktopWidth,boxSizing:'border-box',border:0,transition:'width .18s ease',bgcolor:'background.paper',backgroundImage:'radial-gradient(circle at 10% 0%, rgba(219,162,137,.13), transparent 30%)'}}}>{sidebar}</Drawer><VioletFinish />
   <Box sx={{flex:1,minWidth:0}}><AppBar position="sticky" color="inherit" elevation={0} sx={{borderBottom:'1px solid',borderColor:'divider',bgcolor:theme.palette.mode==='dark'?'rgba(36,31,26,.88)':'rgba(255,252,247,.86)',backdropFilter:'blur(18px)'}}><Toolbar sx={{minHeight:{xs:64,md:74},gap:1.5,px:{md:3}}}>
     {mobile&&<IconButton aria-label="Открыть меню" onClick={()=>setDrawerOpen(true)}><NavigationIcon name="menu"/></IconButton>}
     <Box sx={{flex:1,minWidth:0}}><Typography variant="caption" color="text.secondary" sx={{display:{xs:'none',sm:'block'}}}>Рабочее пространство / {title}</Typography><Typography fontWeight={750} noWrap fontSize={16}>{title}</Typography></Box>
     {user?.employee_id!=null && <Messenger key={user.id} employeeId={user.employee_id}/>}
     {user&&<Tooltip title="Уведомления">
       <IconButton aria-label={notices.data?.count ? `Уведомления, непрочитанных: ${notices.data.count}` : 'Уведомления'}
         onClick={()=>navigate('/notifications')}>
         <Badge color="primary" badgeContent={notices.data?.count}><NavigationIcon name="bell"/></Badge>
       </IconButton>
     </Tooltip>}
     <Tooltip title={mode==='dark'?'Светлая тема':'Тёмная тема'}>
       <IconButton onClick={toggleMode} color="inherit"
         aria-label={mode==='dark'?'Включить светлую тему':'Включить тёмную тему'}>
         {mode==='dark'
           ? <Box component="span" sx={{fontSize:22,lineHeight:1}}>☀</Box>
           : <Box component="span" sx={{fontSize:22,lineHeight:1}}>☾</Box>}
       </IconButton>
     </Tooltip>
     <Divider orientation="vertical" flexItem sx={{my:2,mx:1,display:{xs:'none',sm:'block'}}}/>
     <Button onClick={e=>setAnchor(e.currentTarget)} color="inherit" sx={{textAlign:'left',px:1,gap:1.1,minWidth:0}} aria-label="Меню пользователя" aria-haspopup="true" aria-expanded={Boolean(anchor)}><EmployeeAvatar employeeId={user?.employee_id} sx={{width:35,height:35,bgcolor:'action.selected',color:'primary.main',fontSize:14,fontWeight:800}}>{user?.email?.slice(0,1).toUpperCase()}</EmployeeAvatar><Box sx={{display:{xs:'none',sm:'block'},maxWidth:190}}><Typography variant="body2" noWrap fontWeight={700}>{user?.email}</Typography><Typography variant="caption" color="text.secondary">Личный кабинет</Typography></Box><NavigationIcon name="chevron" sx={{transform:'rotate(90deg)',fontSize:16,display:{xs:'none',sm:'block'}}}/></Button>
     <Menu open={Boolean(anchor)} anchorEl={anchor} onClose={()=>setAnchor(null)} slotProps={{paper:{sx:{minWidth:210,mt:1,boxShadow:'0 12px 35px rgba(60,52,45,.12)'}}}}><MenuItem onClick={()=>{setAnchor(null);navigate('/profile')}}>Мой профиль</MenuItem><MenuItem onClick={()=>{setAnchor(null);navigate('/additional')}}>Дополнительные функции</MenuItem><Divider/><MenuItem onClick={exit} sx={{color:'error.main'}}><NavigationIcon name="logout" sx={{mr:1.5,fontSize:18}}/>Выйти</MenuItem></Menu>
   </Toolbar></AppBar>
   <Box component="main" id="main-content" sx={{mx:'auto',width:'100%',maxWidth:1480,p:{xs:2,sm:3,lg:'36px 42px'},pb:8}}>{exitError&&<Typography color="error" sx={{mb:2}}>{exitError}</Typography>}<ModuleNavigation/><Outlet/></Box>
   </Box>
 </Box>;
}
