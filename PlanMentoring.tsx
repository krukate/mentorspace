import { EmployeeAvatar } from '../../components/EmployeeAvatar';
import { useEffect, useRef, useState, type KeyboardEvent } from 'react';
import { Alert, Button, Stack, TextField, Typography } from '@mui/material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { openChat } from '../mentoring/openChat';
import { useReadMessages } from '../mentoring/useReadMessages';
import { Link, useLocation } from 'react-router-dom';
import { apiFetch } from '../../api/client';
import { useAuth } from '../../app/auth';
import { SectionCard } from '../../components/ui';
import { type PairTask, type TaskHistoryEntry, PairTaskCard } from '../mentoring/PairTaskCard';
import { readableError } from '../surveys/api';
import { Status } from '../mentoring/common';
import { FeedbackProgress, type FeedbackEntry } from '../surveys/FeedbackProgress';

type Outcome = {
  can_message: boolean;
  tasks: { id: number; title: string; status: string; pair: number; feedback: FeedbackEntry[] }[];
};
type PlanMessage = { id: number; sender:number; read_at:string|null; sender_name: string; text: string; created_at: string };

export function PlanMentoring({ planId, pairRole, active, onTaskChange }: { onTaskChange:()=>Promise<void>; planId: number; pairRole?: 'mentor'|'mentee'; active:boolean }) {
  const { user } = useAuth();
  const { hash } = useLocation();
  const outcome = useQuery({
    queryKey: ['plan-mentoring-outcome', user?.id, planId],
    queryFn: () => apiFetch<Outcome>(`/api/v1/plans/${planId}/mentoring-outcome/`),
    refetchInterval: 15000,
  });
  if (outcome.isError) return <Alert severity="error" action={<Button onClick={() => void outcome.refetch()}>Повторить</Button>}>
    Не удалось загрузить итоги наставничества.
  </Alert>;
  if (!outcome.data) return null;
  return <>
    {pairRole && outcome.data.tasks.map(task => <PlanTask key={task.id} id={task.id} role={pairRole} active={active} onTaskChange={onTaskChange} feedback={task.feedback}/>)}
    {!pairRole && outcome.data.tasks.length > 0 && <SectionCard title="Итоги наставничества">
      <Stack spacing={2} divider={<hr />}>
        {outcome.data.tasks.map(task => <Stack key={task.id} alignItems="start" gap={0.5}>
          <Stack direction="row" gap={1} alignItems="center">
            <Button component={Link} to={`/mentoring/pairs/${task.pair}#task-${task.id}`}>{task.title}</Button>
            {task.status === 'completed' ? <Typography variant="body2" color="success.main">Принято наставником</Typography> : <Status value={task.status} />}
          </Stack>
          <FeedbackProgress entries={task.feedback} />
        </Stack>)}
      </Stack>
    </SectionCard>}
    {outcome.data.can_message && <Button id="conversation" onClick={()=>openChat('plan',planId)}>Открыть переписку по ИПР</Button>}
    {hash === '#conversation' && !outcome.data.can_message &&
      <Alert severity="info">Для переписки в ИПР у сотрудника должен быть назначен непосредственный руководитель с ролью «Руководитель».</Alert>}
  </>;
}

function PlanTask({id,role,active,feedback,onTaskChange}: {onTaskChange:()=>Promise<void>;id:number;role:'mentor'|'mentee';active:boolean;feedback:FeedbackEntry[]}) {
  const {user}=useAuth();
  const client=useQueryClient();
  const [error,setError]=useState('');
  const data=useQuery({
    queryKey:['plan-task',user?.id,id],
    queryFn:()=>Promise.all([apiFetch<PairTask>(`/api/v1/mentoring/tasks/${id}/`),
      apiFetch<TaskHistoryEntry[]>(`/api/v1/mentoring/tasks/${id}/history/`)]),
    refetchInterval:15000,
  });
  async function reload(){
    await Promise.all([onTaskChange(),data.refetch(),client.invalidateQueries({queryKey:['plan-mentoring-outcome']})]);
  }
  async function post(path:`/api/${string}`,body:object) {
    try {
      setError('');
      await apiFetch(path,{method:'POST',body:JSON.stringify(body)});
      await reload();
      return true;
    } catch(e){setError(readableError(e));return false;}
  }
  if(data.isError)return <Alert severity="error">Не удалось загрузить задание.</Alert>;
  if(!data.data)return null;
  return <PairTaskCard task={data.data[0]} history={data.data[1]} isMentor={role==='mentor'} isMentee={role==='mentee'}
    active={active} post={post} reload={reload}>
    {error&&<Alert severity="error">{error}</Alert>}<FeedbackProgress entries={feedback}/>
  </PairTaskCard>;
}

export function PlanConversation({ planId, archived, direct=false }: { planId: number; archived: boolean; direct?:boolean }) {
  const { user } = useAuth();
  const { hash } = useLocation();
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const [draft, setDraft] = useState('');
  const [page, setPage] = useState(1);
  const historyRef = useRef<HTMLDivElement>(null);
  const previousLatestId = useRef<number | null>(null);
  const client = useQueryClient();
  const path = direct ? `/api/v1/chats/direct/${planId}/` as const : `/api/v1/plans/${planId}/conversation/` as const;
  const key = [direct ? 'direct-conversation' : 'plan-conversation', user?.id, planId];
  const messages = useQuery({
    queryKey: [...key, page],
    refetchInterval: page === 1 ? 12000 : false,
    queryFn: () => apiFetch<{ results: PlanMessage[]; next: string | null }>(`${path}?page=${page}`),
  });
  useEffect(() => {
    if (hash === '#conversation') document.getElementById('conversation')?.scrollIntoView({ block: 'start' });
  }, [hash, planId]);
  useReadMessages(`${path}read/`, (messages.data?.results??[]).filter(m=>m.sender!==user?.employee_id && !m.read_at).map(m=>m.id),key);
  const send = useMutation({
    mutationFn: () => apiFetch(path, { method: 'POST', body: JSON.stringify({ text: draft.trim() }) }),
    onSuccess: () => {
      setDraft('');
      setPage(1);
      void client.invalidateQueries({ queryKey: key });
    },
  });
  const latestId = messages.data?.results[0]?.id ?? null;
  useEffect(() => {
    if (page !== 1 || latestId === null) return;
    historyRef.current?.scrollTo({ top: historyRef.current.scrollHeight, behavior: previousLatestId.current ? 'smooth' : 'auto' });
    previousLatestId.current = latestId;
  }, [latestId, page]);
  function sendOnEnter(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key !== 'Enter' || event.nativeEvent.isComposing) return;
    event.preventDefault();
    if (event.ctrlKey) {
      const input = inputRef.current;
      if (!input || send.isPending || draft.length - (input.selectionEnd - input.selectionStart) >= 4000) return;
      input.setRangeText('\n', input.selectionStart, input.selectionEnd, 'end');
      setDraft(input.value);
      return;
    }
    inputRef.current?.focus();
    if (draft.trim() && !send.isPending) send.mutate();
  }
  return <div id="conversation" style={{ scrollMarginTop: 88 }}>
    <SectionCard title={direct ? "Личная переписка" : "Переписка по ИПР"}>
      <Stack spacing={2}>
        {messages.isError && <Alert severity="error">Не удалось открыть переписку.</Alert>}
        {messages.data?.results.length === 0 && <Typography color="text.secondary">{direct ? "Сообщений пока нет." : "Здесь сотрудник и руководитель могут обсудить ИПР."}</Typography>}
        <Stack ref={historyRef} spacing={1} sx={{maxHeight:480,overflowY:'auto'}}>
        {[...(messages.data?.results ?? [])].reverse().map(message => <Stack key={message.id} gap={0.5} sx={{ p: 1.5, bgcolor: 'action.hover', borderRadius: 1 }}>
          <EmployeeAvatar employeeId={message.sender} sx={{width:26,height:26,fontSize:12}}/>
                  <Typography variant="caption">{message.sender_name} · {new Date(message.created_at).toLocaleString('ru-RU')}</Typography>
          <Typography sx={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{message.text}</Typography>
        </Stack>)}
        </Stack>
        <Stack direction="row" gap={1}>
          {page > 1 && <Button onClick={() => setPage(page - 1)}>К новым</Button>}
          {messages.data?.next && <Button onClick={() => setPage(page + 1)}>К предыдущим</Button>}
        </Stack>
        {!archived && <Stack spacing={1} component="form" onSubmit={event => {
          event.preventDefault();
          inputRef.current?.focus();
          if (draft.trim() && !send.isPending) send.mutate();
        }}>
          {send.isError && <Alert severity="error">Не удалось отправить сообщение.</Alert>}
          <TextField inputRef={inputRef} label={direct ? "Сообщение" : "Сообщение по ИПР"} multiline minRows={2} value={draft}
            onKeyDown={sendOnEnter}
            slotProps={{ htmlInput: { maxLength: 4000, readOnly: send.isPending } }} onChange={event => setDraft(event.target.value)} />
          <Button type="submit" variant="contained" sx={{ alignSelf: 'start' }} disabled={!draft.trim() || send.isPending}>Отправить сообщение</Button>
        </Stack>}
      </Stack>
    </SectionCard>
  </div>;
}
