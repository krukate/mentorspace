import {
  Box,
  Card,
  CardContent,
  FormControl,
  InputLabel,
  MenuItem,
  Select,
  Stack,
  Typography,
} from '@mui/material';
import { planStatus, type Plan } from './types';

export type PlanDecision = {
  decision: string;
  comment: string;
  created_at: string;
};
export type PlanVersion = {
  version_no: number;
  approved_at: string;
  approved_by: number;
  snapshot: {
    goals: {
      id: number;
      title: string;
      success_criteria: string;
      activities: {
        id: number;
        title: string;
        activity_type: string;
        due_at: string | null;
      }[];
    }[];
    period_start: string;
    period_end: string;
  };
};

type PlanHistoryProps = {
  statusEvents: Plan['status_events'];
  decisions: PlanDecision[];
  versions: PlanVersion[];
  history: number | null;
  onHistoryChange: (version: number) => void;
};

export function PlanHistory({
  statusEvents,
  decisions,
  versions,
  history,
  onHistoryChange,
}: PlanHistoryProps) {
  const latest = versions[versions.length - 1];
  return (
    <>
      <Card>
        <CardContent>
          <Typography variant="h6">История состояний плана</Typography>
          {statusEvents?.length ? (
            statusEvents.map((event) => (
              <Typography key={event.id} variant="body2">
                {new Date(event.created_at).toLocaleString('ru-RU')} ·{' '}
                {planStatus[event.from_status] ?? 'Создание'} →{' '}
                {planStatus[event.to_status] ?? event.to_status} {event.comment}
              </Typography>
            ))
          ) : (
            <Typography color="text.secondary">
              Изменений статуса пока нет
            </Typography>
          )}
        </CardContent>
      </Card>
      <Card>
        <CardContent>
          <Typography variant="h6">Решения по согласованию</Typography>
          {decisions.length ? (
            decisions.map((d, i) => (
              <Typography key={i}>
                {new Date(d.created_at).toLocaleString('ru-RU')} ·{' '}
                {d.decision === 'approved' ? 'Утверждено' : 'Возвращено'} ·{' '}
                {d.comment || 'Без замечания'}
              </Typography>
            ))
          ) : (
            <Typography color="text.secondary">Решений ещё нет</Typography>
          )}
        </CardContent>
      </Card>
      <Card>
        <CardContent>
          <Typography variant="h6">История утверждённых редакций</Typography>
          {versions.length ? (
            <Stack spacing={1}>
              <FormControl size="small">
                <InputLabel>Редакция</InputLabel>
                <Select
                  label="Редакция"
                  value={history ?? latest?.version_no ?? ''}
                  onChange={(e) => onHistoryChange(Number(e.target.value))}
                >
                  {versions.map((v) => (
                    <MenuItem key={v.version_no} value={v.version_no}>
                      Версия {v.version_no} ·{' '}
                      {new Date(v.approved_at).toLocaleDateString('ru-RU')}
                    </MenuItem>
                  ))}
                </Select>
              </FormControl>
              {versions
                .filter((v) => v.version_no === (history ?? latest?.version_no))
                .map((v) => (
                  <Stack key={v.version_no} spacing={1}>
                    <Typography>
                      Период: {v.snapshot.period_start} —{' '}
                      {v.snapshot.period_end}
                    </Typography>
                    {v.snapshot.goals.map((g) => (
                      <Box key={g.id}>
                        <Typography fontWeight={600}>{g.title}</Typography>
                        <Typography variant="body2">
                          Критерий: {g.success_criteria}
                        </Typography>
                        {g.activities.map((a) => (
                          <Typography variant="body2" key={a.id}>
                            • {a.title} ({a.activity_type}) ·{' '}
                            {a.due_at ?? 'без срока'}
                          </Typography>
                        ))}
                      </Box>
                    ))}
                  </Stack>
                ))}
            </Stack>
          ) : (
            <Typography color="text.secondary">
              План ещё не утверждался
            </Typography>
          )}
        </CardContent>
      </Card>
    </>
  );
}
