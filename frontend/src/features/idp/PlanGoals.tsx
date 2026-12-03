import {
  Box,
  Button,
  Card,
  CardContent,
  Divider,
  LinearProgress,
  Stack,
  Typography,
} from '@mui/material';
import { activityStatus, type Activity, type Goal } from './types';

type PlanGoalsProps = {
  goals: Goal[];
  competencies: { id: number; name: string }[];
  editable: boolean;
  canUpdateProgress: boolean;
  canEvaluate: boolean;
  onEditGoal: (goal: Goal) => void;
  onDeleteGoal: (goal: Goal) => void;
  onEditActivity: (goal: Goal, activity: Activity) => void;
  onDeleteActivity: (activity: Activity) => void;
  onAddActivity: (goal: Goal) => void;
  onUpdateProgress: (activity: Activity) => void;
  onEvaluate: (goal: Goal) => void;
};

export function PlanGoals({
  goals,
  competencies,
  editable,
  canUpdateProgress,
  canEvaluate,
  onEditGoal,
  onDeleteGoal,
  onEditActivity,
  onDeleteActivity,
  onAddActivity,
  onUpdateProgress,
  onEvaluate,
}: PlanGoalsProps) {
  return (
    <>
      {goals.map((g) => (
        <Card key={g.id}>
          <CardContent>
            <Stack spacing={2}>
              <Stack
                direction="row"
                justifyContent="space-between"
                alignItems="center"
              >
                <Box>
                  <Typography variant="h6">{g.title}</Typography>
                  <Typography color="text.secondary" variant="body2">
                    Критерий: {g.success_criteria}
                  </Typography>
                  <Typography variant="caption">
                    Компетенция:{' '}
                    {competencies.find((c) => c.id === g.competency)?.name ??
                      'Не указана'}{' '}
                    · Целевой уровень: {g.target_level ?? '—'} · Приоритет:{' '}
                    {g.priority} · Срок: {g.deadline ?? '—'}
                  </Typography>
                </Box>
                {editable && (
                  <Button size="small" onClick={() => onEditGoal(g)}>
                    Изменить
                  </Button>
                )}
                {editable && (
                  <Button
                    color="error"
                    size="small"
                    onClick={() => onDeleteGoal(g)}
                  >
                    Удалить
                  </Button>
                )}
              </Stack>
              <Divider />
              {g.activities.length === 0 ? (
                <Typography color="text.secondary">
                  Мероприятий ещё нет
                </Typography>
              ) : (
                g.activities.map((a) => (
                  <Box
                    key={a.id}
                    sx={{
                      p: 2,
                      border: '1px solid',
                      borderColor: 'divider',
                      borderRadius: 2,
                    }}
                  >
                    <Stack
                      direction={{ xs: 'column', sm: 'row' }}
                      justifyContent="space-between"
                      gap={2}
                    >
                      <Box flex={1}>
                        <Typography fontWeight={600}>{a.title}</Typography>
                        <Typography variant="body2" color="text.secondary">
                          {a.activity_type} · Срок: {a.due_at ?? 'не указан'} ·{' '}
                          {activityStatus[a.status] ?? a.status}
                        </Typography>
                        <Typography
                          variant="caption"
                          color={a.overdue ? 'error' : 'text.secondary'}
                        >
                          {a.overdue ? 'Просрочено' : ' '}{' '}
                          {a.result_summary ?? ''}
                        </Typography>
                        <LinearProgress
                          variant="determinate"
                          value={a.progress}
                          sx={{ mt: 1 }}
                        />
                        <Typography variant="caption">{a.progress}%</Typography>
                      </Box>
                      <Stack gap={1}>
                        {canUpdateProgress && a.status !== 'completed' && (
                          <Button
                            size="small"
                            onClick={() => onUpdateProgress(a)}
                          >
                            Обновить прогресс
                          </Button>
                        )}
                        {editable && (
                          <Button
                            size="small"
                            onClick={() => onEditActivity(g, a)}
                          >
                            Изменить
                          </Button>
                        )}
                        {editable && (
                          <Button
                            size="small"
                            color="error"
                            onClick={() => onDeleteActivity(a)}
                          >
                            Удалить
                          </Button>
                        )}
                      </Stack>
                    </Stack>
                    {a.progress_events.length > 0 && (
                      <Box sx={{ mt: 1 }}>
                        <Typography variant="caption" fontWeight="bold">
                          История выполнения
                        </Typography>
                        {a.progress_events.map((ev) => (
                          <Typography
                            variant="caption"
                            display="block"
                            key={ev.id}
                          >
                            {new Date(ev.created_at).toLocaleString('ru-RU')}:{' '}
                            {activityStatus[ev.to_status] ?? ev.to_status},{' '}
                            {ev.progress}% {ev.comment}
                          </Typography>
                        ))}
                      </Box>
                    )}
                  </Box>
                ))
              )}
              {editable && (
                <Button size="small" onClick={() => onAddActivity(g)}>
                  Добавить мероприятие к цели
                </Button>
              )}
              {canEvaluate && (
                <Button onClick={() => onEvaluate(g)}>
                  Оценить достижение цели
                </Button>
              )}
            </Stack>
          </CardContent>
        </Card>
      ))}
    </>
  );
}
