import { EmployeeAvatar } from './EmployeeAvatar';
import { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Alert, Box, Badge, Button, Drawer, IconButton, List, ListItemButton, ListItemText, Stack, Tooltip, Typography } from '@mui/material';
import { apiFetch } from '../api/client';
import { PairMessages } from '../features/mentoring/PairMessages';
import { PlanConversation } from '../features/idp/PlanMentoring';
import { NavigationIcon } from './NavigationIcon';

import type { Channel } from '../features/mentoring/openChat';
type Chat = Channel & { peer_id: number; name: string; context: string; unread: number; active: boolean };

export function Messenger({employeeId}: {employeeId: number}) {
  const [open, setOpen] = useState(false);
  const [channel, setChannel] = useState<Channel | null>(null);
  const chats = useQuery({
    queryKey: ['chats', employeeId],
    queryFn: () => apiFetch<Chat[]>('/api/v1/chats/'),
    refetchInterval: 10000,
  });
  useEffect(() => {
    function show(event: Event) {
      setChannel((event as CustomEvent<Channel>).detail);
      setOpen(true);
    }
    window.addEventListener('mentorspace-chat', show);
    return () => window.removeEventListener('mentorspace-chat', show);
  }, []);
  const count = chats.data?.reduce((total, chat) => total + chat.unread, 0) ?? 0;
  const selected = chats.data?.find(chat => chat.kind === channel?.kind && chat.id === channel.id);
  return <>
    <Tooltip title="Сообщения"><IconButton aria-label={count ? `Сообщения, непрочитанных: ${count}` : 'Сообщения'}
      onClick={() => {setOpen(true); setChannel(null); void chats.refetch();}}>
      <Badge color="primary" badgeContent={count}><NavigationIcon name="message"/></Badge>
    </IconButton></Tooltip>
    <Drawer anchor="right" open={open} onClose={() => setOpen(false)}
      slotProps={{paper:{sx:{width:{xs:'100%',md:900},maxWidth:'100vw',bgcolor:'background.default'}}}}>
      <Stack direction="row" justifyContent="space-between" alignItems="center" sx={{px:2.5,py:1.6,borderBottom:1,borderColor:'divider',bgcolor:'background.paper'}}>
        <Typography variant="h6">Сообщения</Typography>
        <Button onClick={() => setOpen(false)}>Закрыть</Button>
      </Stack>
      {chats.isError && <Alert severity="error" action={<Button onClick={()=>void chats.refetch()}>Повторить</Button>}>Не удалось загрузить чаты.</Alert>}
      {chats.isSuccess && channel && !selected && <Alert severity="info">Этот чат недоступен.</Alert>}
      <Box sx={{display:'flex', flex:1, minHeight:0}}>
        <List aria-label="Чаты" sx={{display:{xs:selected?'none':'block',md:'block'},width:{xs:'100%',md:300},flexShrink:0,overflowY:'auto',borderRight:1,borderColor:'divider',bgcolor:'background.paper',p:1}}>
          {chats.isPending && <Typography sx={{p:2}}>Загрузка чатов…</Typography>}
          {chats.isSuccess && !chats.data.length && <Typography sx={{p:2}}>Доступных чатов пока нет.</Typography>}
          {chats.data?.map(chat =>
            <ListItemButton key={`${chat.kind}-${chat.id}`} selected={selected?.kind===chat.kind && selected.id===chat.id}
              sx={{gap:1.5,borderRadius:2.5,mb:.5,py:1.2}} onClick={()=>setChannel(chat)}>
              <EmployeeAvatar employeeId={chat.peer_id}>{chat.name[0]}</EmployeeAvatar>
              <ListItemText primary={chat.name} secondary={chat.context}/>
              {chat.unread > 0 && <Box sx={{borderRadius:8,px:1,bgcolor:'primary.main',color:'primary.contrastText'}}>{chat.unread}</Box>}
            </ListItemButton>)}
        </List>
        <Stack spacing={2} sx={{display:{xs:selected?'flex':'none',md:'flex'},p:{xs:2,md:3},minWidth:0,flex:1,overflowY:'auto'}}>
          {selected && open ? <>
            <Stack direction="row" spacing={1.5} alignItems="center">
              <Button sx={{display:{md:'none'}}} onClick={()=>setChannel(null)}>Назад</Button>
              <EmployeeAvatar employeeId={selected.peer_id}>{selected.name[0]}</EmployeeAvatar>
              <Box><Typography fontFamily='"Bricolage Grotesque", sans-serif' fontWeight={700}>{selected.name}</Typography><Typography variant="caption" color="text.secondary">{selected.context}</Typography></Box>
            </Stack>
            {selected.kind === 'pair'
              ? <PairMessages key={selected.id} pairId={selected.id} employeeId={employeeId} active={selected.active}/>
              : <PlanConversation key={`${selected.kind}-${selected.id}`} direct={selected.kind==="direct"} planId={selected.id} archived={!selected.active}/>}
          </> : <Typography sx={{m:'auto',alignSelf:'center'}} color="text.secondary">Выберите чат</Typography>}
        </Stack>
      </Box>
    </Drawer>
  </>;
}
