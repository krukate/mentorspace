import { Button, Stack, Typography } from '@mui/material';
import { Link } from 'react-router-dom';

export type FeedbackEntry = {
  task: number;
  scores: {question:string;value:number;max:number|null}[];
  role: 'mentor' | 'mentee';
  title: string;
  status: 'pending' | 'completed';
  assignment: number | null;
  template: number | null;
  response: number | null;
};

export function FeedbackProgress({ entries }: { entries: FeedbackEntry[] }) {
  if (entries.length === 0) return null;
  const completed = entries.filter(entry => entry.status === 'completed').length;
  return <Stack spacing={0.5} alignItems="start">
    <Typography variant="body2">Анкеты обратной связи заполнены: {completed} из 2</Typography>
    {entries.map(entry=><Stack key={entry.role}>
      <Typography variant="body2">{entry.title} · {entry.status==='completed'?'Заполнена':'Ожидает ответа'}</Typography>
      {entry.scores?.map(score=><Typography key={score.question}>{score.question} — {score.value}{score.max ? ` из ${score.max}` : ''}</Typography>)}
    </Stack>)}
    {entries.map(entry => entry.response ? <Button key={entry.role} component={Link} to={`/surveys/results/${entry.response}`}>
      Мой ответ: {entry.title}
    </Button> : entry.assignment && entry.template ? <Button key={entry.role} component={Link}
      to={`/surveys/${entry.template}/fill?assignment_id=${entry.assignment}`}>
      Заполнить: {entry.title}
    </Button> : null)}
  </Stack>;
}
