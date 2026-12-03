import { useState, type ReactNode } from 'react';
import { Button, Card, CardContent, Stack, TextField, Typography } from '@mui/material';
import { openChat } from './openChat';
import { Status } from './common';
import { TaskDeadline } from './TaskDeadline';

export type PairTask = {
  id: number;
  plan_id: number | null;
  title: string;
  description: string;
  acceptance_criteria?: string | null;
  status: string;
  due_at: string | null;
};

export type TaskHistoryEntry = {
  submission: { id: number; attempt_no: number; result_text: string };
  review: { accepted: boolean; comment: string } | null;
};

export function PairTaskCard({
  task, active, isMentor, isMentee, history, post, reload, children,
}: {
  task: PairTask;
  active: boolean;
  isMentor: boolean;
  isMentee: boolean;
  history: TaskHistoryEntry[];
  post: (path: `/api/${string}`, data: object) => Promise<boolean>;
  reload: () => Promise<void>;
  children?: ReactNode;
}) {
  const [result, setResult] = useState('');
  const [comment, setComment] = useState('');
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const canSubmit = active && (task.status === 'assigned' || task.status === 'revision');
  const taskPath = `/api/v1/mentoring/tasks/${task.id}` as const;

  async function act(path: `/api/${string}`, data: object, clear: () => void) {
    setBusy(true);
    try {
      if (await post(path, data)) clear();
    } finally {
      setBusy(false);
    }
  }

  return <Card id={`task-${task.id}`} sx={{ scrollMarginTop: 88 }}>
    <CardContent><Stack spacing={2}>
      <Stack direction="row" gap={1} alignItems="center" flexWrap="wrap">
        <Typography variant="h6">{task.title}</Typography>
        {task.status === 'completed' ? <Typography color="success.main" variant="body2">Принято наставником</Typography> : <Status value={task.status} />}
      </Stack>
      <Typography>{task.description}</Typography>
      {task.acceptance_criteria && <Typography>Критерий готовности · {task.acceptance_criteria}</Typography>}
      {task.due_at && <Typography>Срок · {new Date(task.due_at).toLocaleDateString('ru-RU')}</Typography>}
      {isMentee && task.plan_id && <Button onClick={()=>task.plan_id && openChat('plan',task.plan_id)} sx={{ alignSelf: 'start' }}>
        Написать руководителю в ИПР
      </Button>}
      {isMentor && canSubmit && <Stack spacing={1}>
        <TaskDeadline taskId={task.id} deadline={task.due_at} onSaved={reload} />
        <TextField label="Причина отмены" value={reason} onChange={event => setReason(event.target.value)} />
        <Button color="error" disabled={busy || !reason.trim()} sx={{ alignSelf: 'start' }}
          onClick={() => void act(`${taskPath}/cancel/`, { reason }, () => setReason(''))}>
          Отменить задание
        </Button>
      </Stack>}
      {history.map(({ submission, review }) => <Card key={submission.id} variant="outlined">
        <CardContent><Stack spacing={1}>
          <Typography>Попытка {submission.attempt_no}: {submission.result_text}</Typography>
          <Typography>Проверка: {review ? (review.accepted ? 'Принято' : 'Возвращено — ' + review.comment) : 'Ожидается'}</Typography>
          {isMentor && active && task.status === 'review' && !review && <>
            <TextField label="Комментарий" value={comment} onChange={event => setComment(event.target.value)} />
            <Stack direction="row" gap={1} flexWrap="wrap">
              <Button variant="contained" disabled={busy} onClick={() => void act(
                `/api/v1/mentoring/submissions/${submission.id}/review/`, { accepted: true, comment }, () => setComment(''),
              )}>Принять задание</Button>
              <Button disabled={busy || !comment.trim()} onClick={() => void act(
                `/api/v1/mentoring/submissions/${submission.id}/review/`, { accepted: false, comment }, () => setComment(''),
              )}>Вернуть на доработку</Button>
            </Stack>
          </>}
        </Stack></CardContent>
      </Card>)}
      {isMentee && canSubmit && <Stack spacing={1}>
        <TextField multiline label="Результат выполнения" helperText="Коротко опишите, что готово."
          value={result} onChange={event => setResult(event.target.value)} />
        <Button variant="contained" disabled={busy || !result.trim()} sx={{ alignSelf: 'start' }}
          onClick={() => void act(`${taskPath}/submit/`, { result_text: result }, () => setResult(''))}>
          Отметить готовность
        </Button>
      </Stack>}
      {children}
    </Stack></CardContent>
  </Card>;
}
