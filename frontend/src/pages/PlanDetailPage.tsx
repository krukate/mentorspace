import { useEffect, useState } from 'react';
import { Link as RouterLink, useParams } from 'react-router-dom';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControl,
  InputLabel,
  LinearProgress,
  MenuItem,
  Select,
  Skeleton,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import { apiFetch, apiList } from '../api/client';
import { useAuth } from '../app/auth';
import {
  emptyActivity,
  emptyGoal,
  PlanEditors,
} from '../features/idp/PlanEditors';
import { PlanMentoring } from '../features/idp/PlanMentoring';
import { PlanGoals } from '../features/idp/PlanGoals';
import {
  PlanHistory,
  type PlanDecision,
  type PlanVersion,
} from '../features/idp/PlanHistory';
import {
  type Activity,
  type Goal,
  type Plan,
  planStatus,
  errorMessage,
} from '../features/idp/types';
export function PlanDetailPage() {
  const { id } = useParams();
  const { user, hasRole } = useAuth();
  const [plan, setPlan] = useState<Plan | null>(null),
    [versions, setVersions] = useState<PlanVersion[]>([]),
    [decisions, setDecisions] = useState<PlanDecision[]>([]),
    [competencies, setCompetencies] = useState<{ id: number; name: string }[]>(
      [],
    ),
    [error, setError] = useState(''),
    [message, setMessage] = useState(''),
    [loading, setLoading] = useState(true),
    [busy, setBusy] = useState(false);
  const [goal, setGoal] = useState(emptyGoal),
    [activity, setActivity] = useState(emptyActivity),
    [goalEditId, setGoalEditId] = useState<number | null>(null),
    [activityEditId, setActivityEditId] = useState<number | null>(null),
    [goalId, setGoalId] = useState(''),
    [comment, setComment] = useState(''),
    [targetActivity, setTargetActivity] = useState<Activity | null>(null),
    [progress, setProgress] = useState(0),
    [progressStatus, setProgressStatus] = useState('in_progress'),
    [result, setResult] = useState(''),
    [progressComment, setProgressComment] = useState(''),
    [evaluation, setEvaluation] = useState('achieved'),
    [evaluationGoal, setEvaluationGoal] = useState<Goal | null>(null),
    [history, setHistory] = useState<number | null>(null);
  const isOwner = plan?.employee === user?.employee_id;
  const editable =
    (plan?.pair ? plan.mentor === user?.employee_id && plan.pair_status === 'active' : isOwner) &&
    (plan?.status === 'draft' || plan?.status === 'revision') &&
    !plan?.archived_at;
  const canReview = hasRole('manager') && plan?.manager === user?.employee_id;
  async function refresh() {
    const [p, v, d] = await Promise.all([
      apiFetch<Plan>(`/api/v1/plans/${id}/`),
      apiFetch<PlanVersion[]>(`/api/v1/plans/${id}/versions/`),
      apiFetch<typeof decisions>(`/api/v1/plans/${id}/decisions/`),
    ]);
    setPlan(p);
    setVersions(v);
    setDecisions(d);
  }
  useEffect(() => {
    let mounted = true;
    setLoading(true);
    refresh()
      .catch((e) => {
        if (mounted) setError(errorMessage(e));
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });
    apiList<{id:number; name:string}>('/api/v1/competencies/')
      .then(setCompetencies)
      .catch(() => {});
    return () => {
      mounted = false;
    };
  }, [id]);
  async function run(task: () => Promise<unknown>, success: string) {
    setBusy(true);
    setError('');
    setMessage('');
    try {
      await task();
      await refresh();
      setMessage(success);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }
  const send = (url: string, data: object = {}) =>
    apiFetch(`/api/v1/${url}`, { method: 'POST', body: JSON.stringify(data) });
  function editProgress(a: Activity) {
    setTargetActivity(a);
    setProgress(a.progress);
    setProgressStatus(
      a.status === 'completed'
        ? 'completed'
        : a.status === 'planned'
          ? 'in_progress'
          : a.status,
    );
    setResult(a.result_summary ?? '');
    setProgressComment('');
  }
  function editGoal(g: Goal) {
    setGoalEditId(g.id);
    setGoal({
      title: g.title,
      success_criteria: g.success_criteria,
      competency: String(g.competency ?? ''),
      target_level: String(g.target_level ?? ''),
      priority: g.priority,
      deadline: g.deadline ?? '',
      share_with_mentor: g.share_with_mentor,
    });
    document.getElementById('goal-form')?.focus();
  }

  function deleteGoal(g: Goal) {
    if (window.confirm('Удалить цель без мероприятий?'))
      run(
        () =>
          apiFetch(`/api/v1/goals/${g.id}/`, {
            method: 'DELETE',
          }),
        'Цель удалена',
      );
  }

  function editActivity(g: Goal, a: Activity) {
    setActivityEditId(a.id);
    setGoalId(String(g.id));
    setActivity({
      title: a.title,
      activity_type: a.activity_type,
      due_at: a.due_at ?? '',
      responsible: String(a.responsible ?? ''),
    });
    document.getElementById('activity-form')?.focus();
  }

  function deleteActivity(a: Activity) {
    if (window.confirm('Удалить мероприятие?'))
      run(
        () =>
          apiFetch(`/api/v1/activities/${a.id}/`, {
            method: 'DELETE',
          }),
        'Мероприятие удалено',
      );
  }

  function addActivity(g: Goal) {
    setGoalId(String(g.id));
    document.getElementById('activity-form')?.focus();
  }

  function saveGoal() {
    return run(
      async () => {
        await apiFetch(
          goalEditId
            ? `/api/v1/goals/${goalEditId}/`
            : `/api/v1/plans/${id}/goals/`,
          {
            method: goalEditId ? 'PATCH' : 'POST',
            body: JSON.stringify({
              ...goal,
              competency: goal.competency ? Number(goal.competency) : null,
              target_level: goal.target_level
                ? Number(goal.target_level)
                : null,
              deadline: goal.deadline || null,
            }),
          },
        );
        setGoal(emptyGoal);
        setGoalEditId(null);
      },
      goalEditId ? 'Цель изменена' : 'Цель добавлена',
    );
  }

  function saveActivity() {
    return run(
      async () => {
        await apiFetch(
          activityEditId
            ? `/api/v1/activities/${activityEditId}/`
            : `/api/v1/goals/${goalId}/activities/`,
          {
            method: activityEditId ? 'PATCH' : 'POST',
            body: JSON.stringify({
              ...activity,
              due_at: activity.due_at || null,
              responsible: plan?.employee,
            }),
          },
        );
        setActivity(emptyActivity);
        setActivityEditId(null);
      },
      activityEditId ? 'Мероприятие изменено' : 'Мероприятие добавлено',
    );
  }

  if (loading) return <Skeleton variant="rounded" height={400} />;
  if (!plan) return <Alert severity="error">{error || 'План не найден'}</Alert>;
  return (
    <Stack spacing={3}>
      <Stack
        direction={{ xs: 'column', sm: 'row' }}
        justifyContent="space-between"
        gap={2}
      >
        <Box>
          <Typography variant="h4" fontWeight={700}>
            ИПР №{plan.id}
          </Typography>
          <Typography color="text.secondary">
            {plan.period_start} — {plan.period_end} · Сотрудник #{plan.employee}
          </Typography>
        </Box>
        <Chip
          label={
            plan.archived_at
              ? 'В архиве'
              : (planStatus[plan.status] ?? plan.status)
          }
          color={plan.status === 'active' ? 'success' : 'default'}
        />
      </Stack>
      {error && (
        <Alert severity="error" onClose={() => setError('')}>
          {error}
        </Alert>
      )}
      {message && (
        <Alert severity="success" onClose={() => setMessage('')}>
          {message}
        </Alert>
      )}
      <Stack direction={{ xs: 'column', sm: 'row' }} gap={2}>
        {[
          ['Прогресс', `${plan.progress}%`],
          ['Целей', plan.goal_count],
          ['Мероприятий', plan.activity_count],
          ['Просрочено', plan.overdue_count],
        ].map(([key, val]) => (
          <Card key={key} sx={{ flex: 1 }}>
            <CardContent>
              <Typography color="text.secondary">{key}</Typography>
              <Typography variant="h4">{val}</Typography>
              {key === 'Прогресс' && (
                <LinearProgress variant="determinate" value={plan.progress} />
              )}
            </CardContent>
          </Card>
        ))}
      </Stack>
      <Stack direction="row" flexWrap="wrap" gap={1}>
        {editable && (
          <>
            <Button component={RouterLink} to={`/plans/${id}/edit`}>
              Изменить период
            </Button>
            <Button
              disabled={busy || !plan.goals.length || plan.goals.some(item=>!item.activities.length)}
              variant="contained"
              onClick={() =>
                run(
                  () => send(`plans/${id}/submit/`),
                  'План отправлен на согласование',
                )
              }
            >
              Отправить на согласование
            </Button>
          </>
        )}
        {!plan.pair && isOwner && plan.status === 'active' && (
          <Button
            disabled={busy}
            onClick={() =>
              run(
                () => send(`plans/${id}/start-revision/`),
                'Начата новая редакция',
              )
            }
          >
            Пересмотреть план
          </Button>
        )}
        {canReview && plan.status === 'pending_approval' && (
          <>
            {plan.pair && <Button variant="contained" disabled={busy} onClick={() =>
              run(() => send(`plans/${id}/approve/`), 'ИПР согласован, задания доступны сотруднику')
            }>Согласовать ИПР</Button>}
            <Button
              color="warning"
              disabled={busy || !comment.trim()}
              onClick={() =>
                run(
                  () => send(`plans/${id}/return/`, { comment }),
                  'План возвращён',
                )
              }
            >
              Вернуть на доработку
            </Button>
          </>
        )}
        {canReview && plan.status === 'active' && (
          <Button
            disabled={busy}
            onClick={() =>
              run(() => send(`plans/${id}/complete/`), 'План завершён')
            }
          >
            Завершить ИПР
          </Button>
        )}
        {!plan.pair && (isOwner || hasRole('hr', 'admin')) &&
          ['draft', 'completed'].includes(plan.status) &&
          !plan.archived_at && (
            <Button
              color="warning"
              disabled={busy}
              onClick={() => {
                if (
                  window.confirm('Архивировать ИПР? Это действие необратимо.')
                )
                  run(() => send(`plans/${id}/archive/`), 'План архивирован');
              }}
            >
              Архивировать
            </Button>
          )}
      </Stack>
      {canReview && plan.status === 'pending_approval' && (
        <TextField
          label="Замечание руководителя (обязательно для возврата)"
          multiline
          minRows={2}
          value={comment}
          onChange={(e) => setComment(e.target.value)}
        />
      )}
      <PlanMentoring key={plan.id} planId={plan.id} onTaskChange={refresh} active={plan.pair_status==="active" && plan.status==="active"} pairRole={plan.pair ? isOwner ? "mentee" : plan.mentor === user?.employee_id ? "mentor" : undefined : undefined} />
      <PlanGoals
        goals={plan.goals}
        competencies={competencies}
        editable={editable}
        canUpdateProgress={
          !plan.pair && isOwner && plan.status === 'active' && !plan.archived_at
        }
        canEvaluate={canReview && plan.status === 'active'}
        onEditGoal={editGoal}
        onDeleteGoal={deleteGoal}
        onEditActivity={editActivity}
        onDeleteActivity={deleteActivity}
        onAddActivity={addActivity}
        onUpdateProgress={editProgress}
        onEvaluate={setEvaluationGoal}
      />
      {editable && (
        <PlanEditors
          createCompetency={async (data) => {
            const item = await apiFetch<{id:number; name:string}>(`/api/v1/plans/${id}/competencies/`, {
              method:'POST', body:JSON.stringify(data),
            });
            setCompetencies(items => [...items, item]);
            setGoal(current => ({...current, competency:String(item.id)}));
          }}
          paired={Boolean(plan.pair)}
          goal={goal}
          activity={activity}
          goalEditId={goalEditId}
          activityEditId={activityEditId}
          goalId={goalId}
          busy={busy}
          competencies={competencies}
          goals={plan.goals}
          setGoal={setGoal}
          setActivity={setActivity}
          setGoalId={setGoalId}
          saveGoal={saveGoal}
          saveActivity={saveActivity}
        />
      )}
      <PlanHistory
        statusEvents={plan.status_events}
        decisions={decisions}
        versions={versions}
        history={history}
        onHistoryChange={setHistory}
      />
      <Dialog
        open={Boolean(targetActivity)}
        onClose={() => setTargetActivity(null)}
        fullWidth
      >
        <DialogTitle>Отметить выполнение</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ pt: 1 }}>
            <Typography>{targetActivity?.title}</Typography>
            <FormControl>
              <InputLabel>Состояние</InputLabel>
              <Select
                label="Состояние"
                value={progressStatus}
                onChange={(e) => {
                  setProgressStatus(e.target.value);
                  if (e.target.value === 'completed') setProgress(100);
                }}
              >
                <MenuItem value="in_progress">В работе</MenuItem>
                <MenuItem value="completed">Выполнено</MenuItem>
              </Select>
            </FormControl>
            <TextField
              label="Прогресс (%)"
              type="number"
              value={progress}
              onChange={(e) => setProgress(Number(e.target.value))}
              slotProps={{ htmlInput: { min: 0, max: 100 } }}
            />
            <TextField
              label="Комментарий"
              value={progressComment}
              onChange={(e) => setProgressComment(e.target.value)}
            />
            {progressStatus === 'completed' && (
              <TextField
                label="Описание результата"
                required
                multiline
                value={result}
                onChange={(e) => setResult(e.target.value)}
              />
            )}
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setTargetActivity(null)}>Отмена</Button>
          <Button
            disabled={
              busy ||
              progress < 0 ||
              progress > 100 ||
              (progressStatus === 'completed' && !result.trim())
            }
            onClick={() =>
              run(async () => {
                await send(`activities/${targetActivity?.id}/progress/`, {
                  status: progressStatus,
                  progress,
                  comment: progressComment,
                  result_summary: result,
                });
                setTargetActivity(null);
              }, 'Прогресс сохранён')
            }
          >
            Сохранить
          </Button>
        </DialogActions>
      </Dialog>
      <Dialog
        open={Boolean(evaluationGoal)}
        onClose={() => setEvaluationGoal(null)}
      >
        <DialogTitle>Оценка достижения цели</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ pt: 1 }}>
            <Typography>{evaluationGoal?.title}</Typography>
            <FormControl>
              <InputLabel>Результат</InputLabel>
              <Select
                value={evaluation}
                label="Результат"
                onChange={(e) => setEvaluation(e.target.value)}
              >
                <MenuItem value="achieved">Достигнута</MenuItem>
                <MenuItem value="partial">Частично достигнута</MenuItem>
                <MenuItem value="not_achieved">Не достигнута</MenuItem>
              </Select>
            </FormControl>
            <TextField
              multiline
              label="Комментарий"
              value={comment}
              onChange={(e) => setComment(e.target.value)}
            />
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setEvaluationGoal(null)}>Отмена</Button>
          <Button
            onClick={() =>
              run(async () => {
                await send(`goals/${evaluationGoal?.id}/evaluate/`, {
                  result: evaluation,
                  comment,
                });
                setEvaluationGoal(null);
              }, 'Оценка сохранена')
            }
          >
            Сохранить
          </Button>
        </DialogActions>
      </Dialog>
    </Stack>
  );
}
