import { useState } from "react";
import { errorMessage } from "./types";
import { Alert,
  Button,
  Card,
  CardContent,
  Checkbox,
  Divider,
  FormControl,
  FormControlLabel,
  InputLabel,
  MenuItem,
  Select,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import type { Goal } from './types';

export const emptyGoal = {
  title: '',
  success_criteria: '',
  competency: '',
  target_level: '',
  priority: 2,
  deadline: '',
  share_with_mentor: false,
};
export const emptyActivity = {
  title: '',
  activity_type: 'practice',
  due_at: '',
  responsible: '',
};

type PlanEditorsProps = {
  createCompetency: (data:{name:string; code:string; type:string}) => Promise<void>;
  paired: boolean;
  goal: typeof emptyGoal;
  activity: typeof emptyActivity;
  goalEditId: number | null;
  activityEditId: number | null;
  goalId: string;
  busy: boolean;
  competencies: { id: number; name: string }[];
  goals: Goal[];
  setGoal: (value: typeof emptyGoal) => void;
  setActivity: (value: typeof emptyActivity) => void;
  setGoalId: (value: string) => void;
  saveGoal: () => void;
  saveActivity: () => void;
};

export function PlanEditors({
  createCompetency, paired,
  goal,
  activity,
  goalEditId,
  activityEditId,
  goalId,
  busy,
  competencies,
  goals,
  setGoal,
  setActivity,
  setGoalId,
  saveGoal,
  saveActivity,
}: PlanEditorsProps) {
  const [newSkill, setNewSkill] = useState(false);
  const [skill, setSkill] = useState({name:'', code:'', type:''});
  const [savingSkill, setSavingSkill] = useState(false);
  const [skillError, setSkillError] = useState('');
  async function addSkill() {
    setSavingSkill(true); setSkillError('');
    try {
      await createCompetency(skill);
      setSkill({name:'', code:'', type:''}); setNewSkill(false);
    } catch (e) { setSkillError(errorMessage(e)); }
    finally { setSavingSkill(false); }
  }
  return (
    <Card>
      <CardContent>
        <Stack spacing={2}>
          <Typography variant="h6" id="goal-form" tabIndex={-1}>
            {goalEditId ? 'Изменить цель' : 'Добавить цель'}
          </Typography>
          <TextField
            label="Наименование цели"
            value={goal.title}
            onChange={(e) => setGoal({ ...goal, title: e.target.value })}
          />
          <TextField
            label="Измеримые критерии достижения"
            multiline
            minRows={2}
            value={goal.success_criteria}
            onChange={(e) =>
              setGoal({ ...goal, success_criteria: e.target.value })
            }
          />
          {!paired && <FormControlLabel
            label="Показывать наставнику названия цели и мероприятий после утверждения ИПР"
            control={
              <Checkbox
                checked={goal.share_with_mentor}
                onChange={(e) =>
                  setGoal({ ...goal, share_with_mentor: e.target.checked })
                }
              />
            }
          />}
          <FormControl>
            <InputLabel>Компетенция</InputLabel>
            <Select
              label="Компетенция"
              value={goal.competency}
              onChange={(e) =>
                setGoal({ ...goal, competency: String(e.target.value) })
              }
            >
              <MenuItem value="">Без привязки</MenuItem>
              {competencies.map((c) => (
                <MenuItem value={String(c.id)} key={c.id}>
                  {c.name}
                </MenuItem>
              ))}
            </Select>
          </FormControl>
          <Button disabled={savingSkill} onClick={()=>setNewSkill(!newSkill)}>{newSkill ? 'Закрыть форму компетенции' : 'Новая компетенция'}</Button>
          {newSkill && <Stack spacing={1}>
            {skillError && <Alert severity="error">{skillError}</Alert>}
            <TextField label="Название компетенции" value={skill.name} onChange={e=>setSkill({...skill,name:e.target.value})}/>
            <TextField label="Уникальный код" value={skill.code} onChange={e=>setSkill({...skill,code:e.target.value})}/>
            <TextField label="Тип компетенции" value={skill.type} onChange={e=>setSkill({...skill,type:e.target.value})}/>
            <Button disabled={savingSkill || Object.values(skill).some(v=>!v.trim())} onClick={addSkill}>Сохранить и выбрать</Button>
          </Stack>}
          <TextField
            label="Целевой уровень (1–5)"
            type="number"
            value={goal.target_level}
            onChange={(e) => setGoal({ ...goal, target_level: e.target.value })}
            disabled={!goal.competency}
            slotProps={{ htmlInput: { min: 1, max: 5 } }}
          />
          <TextField
            label="Срок цели"
            type="date"
            slotProps={{ inputLabel: { shrink: true } }}
            value={goal.deadline}
            onChange={(e) => setGoal({ ...goal, deadline: e.target.value })}
          />
          <FormControl>
            <InputLabel>Приоритет</InputLabel>
            <Select
              label="Приоритет"
              value={goal.priority}
              onChange={(e) =>
                setGoal({ ...goal, priority: Number(e.target.value) })
              }
            >
              <MenuItem value={1}>Высокий</MenuItem>
              <MenuItem value={2}>Обычный</MenuItem>
              <MenuItem value={3}>Низкий</MenuItem>
            </Select>
          </FormControl>
          <Button
            variant="contained"
            disabled={
              busy || !goal.title.trim() || !goal.success_criteria.trim()
            }
            onClick={saveGoal}
          >
            {goalEditId ? 'Сохранить цель' : 'Добавить цель'}
          </Button>
          <Divider />
          <Typography variant="h6" id="activity-form" tabIndex={-1}>
            {activityEditId ? 'Изменить мероприятие' : 'Добавить мероприятие'}
          </Typography>
          <FormControl>
            <InputLabel>Цель</InputLabel>
            <Select
              label="Цель"
              value={goalId}
              onChange={(e) => setGoalId(e.target.value)}
            >
              {goals.map((g) => (
                <MenuItem value={String(g.id)} key={g.id}>
                  {g.title}
                </MenuItem>
              ))}
            </Select>
          </FormControl>
          <TextField
            label="Действие"
            value={activity.title}
            onChange={(e) =>
              setActivity({ ...activity, title: e.target.value })
            }
          />
          <FormControl>
            <InputLabel>Тип мероприятия</InputLabel>
            <Select
              label="Тип мероприятия"
              value={activity.activity_type}
              onChange={(e) =>
                setActivity({ ...activity, activity_type: e.target.value })
              }
            >
              <MenuItem value="practice">Практика</MenuItem>
              <MenuItem value="course">Курс</MenuItem>
              <MenuItem value="mentoring">Наставничество</MenuItem>
              <MenuItem value="reading">Самостоятельное изучение</MenuItem>
            </Select>
          </FormControl>
          <TextField
            label="Срок мероприятия"
            type="date"
            slotProps={{ inputLabel: { shrink: true } }}
            value={activity.due_at}
            onChange={(e) =>
              setActivity({ ...activity, due_at: e.target.value })
            }
          />
          <Button
            disabled={busy || !goalId || !activity.title.trim()}
            variant="contained"
            onClick={saveActivity}
          >
            {activityEditId ? 'Сохранить мероприятие' : 'Добавить мероприятие'}
          </Button>
        </Stack>
      </CardContent>
    </Card>
  );
}
