from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError, PermissionDenied
from apps.accounts.permissions import has_role
from apps.communications.services import notify
from apps.audit.services import record_event
from .models import DevelopmentPlan, DevelopmentPlanVersion, PlanDecision, DevelopmentGoal, GoalEvaluation, PlanStatusEvent

EDITABLE = ('draft', 'revision')

def can_read(actor, plan):
    return actor.is_active and (plan.employee.user_id == actor.pk or has_role(actor, 'hr', 'admin') or (has_role(actor, 'manager') and plan.employee.manager_id is not None and plan.employee.manager.user_id == actor.pk))

def pair_mentor(actor, plan):
    return bool(plan.pair_id and plan.pair.mentor.user_id == actor.pk and plan.pair.status == "active")

def can_edit(actor, plan):
    return actor.is_active and (pair_mentor(actor, plan) if plan.pair_id else plan.employee.user_id == actor.pk) and plan.status in EDITABLE and not plan.archived_at

def require_manager(actor, plan):
    if not actor.is_active or not (has_role(actor, 'manager') and plan.employee.manager_id is not None and plan.employee.manager.user_id == actor.pk):
        raise PermissionDenied('Решение принимает непосредственный руководитель')
    employee = getattr(actor, 'employee', None)
    if employee is None:
        raise ValidationError('Требуется профиль сотрудника')
    return employee

def require_edit(actor, plan):
    locked = DevelopmentPlan.objects.select_for_update(of=("self",)).get(pk=plan.pk)
    if not can_edit(actor, locked):
        raise PermissionDenied('План доступен для изменений только его автору в черновике или пересмотре')

def validate_contents(plan):
    goals = list(plan.goals.prefetch_related('activities'))
    if not goals or any(not g.title.strip() or not g.success_criteria.strip() or not g.activities.exists() for g in goals):
        raise ValidationError('Для отправки нужны цели с критериями и хотя бы одним мероприятием в каждой цели')
    return goals

@transaction.atomic
def submit(plan_id, actor):
    plan = DevelopmentPlan.objects.select_for_update(of=('self',)).select_related('employee').get(pk=plan_id)
    require_edit(actor, plan)
    if plan.pair_id:
        manager = plan.employee.manager
        if not manager or not has_role(manager.user, 'manager'):
            raise ValidationError("Для согласования назначьте сотруднику действующего руководителя.")
    validate_contents(plan)
    old_status = plan.status
    plan.status = 'pending_approval'
    plan.save(update_fields=['status', 'updated_at'])
    event = PlanStatusEvent.objects.create(plan=plan, actor=actor.employee, from_status=old_status, to_status=plan.status)
    if plan.pair_id:
        notify(manager.pk, 'plan_review_requested', event.pk, 'ИПР ожидает вашего согласования', f'/plans/{plan.pk}')
    record_event(actor, "idp_status_changed", "idp_plan", plan.pk, before=old_status, after=plan.status)
    return plan

@transaction.atomic
def decide(plan_id, actor, approved, comment=''):
    plan = DevelopmentPlan.objects.select_for_update(of=('self',)).select_related('employee__manager').get(pk=plan_id)
    reviewer = require_manager(actor, plan)
    if approved and not plan.pair_id:
        raise PermissionDenied("Утверждение доступно для ИПР пары.")
    if plan.pair_id and plan.pair.status != "active":
        raise PermissionDenied("Согласование доступно для действующей пары.")
    if plan.archived_at or plan.status != 'pending_approval':
        raise ValidationError('План не находится на согласовании')
    if not isinstance(comment, str):
        raise ValidationError({'comment': 'Комментарий должен быть строкой'})
    if not approved and not comment.strip():
        raise ValidationError({'comment': 'При возврате обязательно замечание'})
    goals = validate_contents(plan) if approved else []
    old_status = plan.status
    PlanDecision.objects.create(plan=plan, reviewer=reviewer, decision='approved' if approved else 'returned', comment=comment)
    if approved:
        snapshot = {'schema_version': 1, 'plan_id': plan.pk, 'employee_id': plan.employee_id,
                    'period_start': plan.period_start.isoformat(), 'period_end': plan.period_end.isoformat(),
                    'goals': [{'id': g.pk, 'title': g.title, 'success_criteria': g.success_criteria,
                               'competency_id': g.competency_id, 'target_level': g.target_level,
                               'share_with_mentor': g.share_with_mentor,
                               'deadline': g.deadline.isoformat() if g.deadline else None, 'priority': g.priority,
                               'activities': [{'id': a.pk, 'title': a.title, 'activity_type': a.activity_type,
                                               'due_at': a.due_at.isoformat() if a.due_at else None, 'responsible_id': a.responsible_id}

                                              for a in g.activities.all()]} for g in goals]}
        last = plan.versions.order_by('-version_no').first()
        DevelopmentPlanVersion.objects.create(plan=plan, version_no=(last.version_no + 1 if last else 1), snapshot=snapshot, approved_by=reviewer)
        if plan.pair_id:
            from datetime import datetime, time
            from apps.mentoring.models import MentoringTask
            for goal in goals:
                for activity in goal.activities.all():
                    due = activity.due_at or goal.deadline or plan.period_end
                    MentoringTask.objects.create(
                        pair_id=plan.pair_id, activity=activity, title=activity.title,
                        description=goal.title, acceptance_criteria=goal.success_criteria,
                        due_at=timezone.make_aware(datetime.combine(due, time.max)),
                    )
            notify(plan.employee_id, "plan_approved", plan.pk, "Руководитель утвердил ИПР", f"/plans/{plan.pk}")
        plan.status = 'active'
    else:
        plan.status = 'revision'
    plan.save(update_fields=['status', 'updated_at'])
    event = PlanStatusEvent.objects.create(plan=plan, actor=reviewer, from_status=old_status, to_status=plan.status, comment=comment)
    if plan.pair_id:
        notify(plan.pair.mentor_id, 'plan_decision', event.pk, 'ИПР согласован' if approved else 'ИПР возвращён на доработку', f'/plans/{plan.pk}')
    record_event(actor, "idp_status_changed", "idp_plan", plan.pk, before=old_status, after=plan.status)
    return plan

@transaction.atomic
def start_revision(plan_id, actor):
    plan = DevelopmentPlan.objects.select_for_update(of=('self',)).select_related('employee').get(pk=plan_id)
    if plan.pair_id or plan.archived_at or plan.employee.user_id != actor.pk or plan.status != 'active':
        raise PermissionDenied('Начать пересмотр может автор активного плана')
    old_status = plan.status
    plan.status = 'revision'
    plan.save(update_fields=['status','updated_at'])
    PlanStatusEvent.objects.create(plan=plan, actor=actor.employee, from_status=old_status, to_status=plan.status)
    record_event(actor, "idp_status_changed", "idp_plan", plan.pk, before=old_status, after=plan.status)
    return plan

@transaction.atomic
def evaluate(goal, actor, result, comment=''):
    plan = DevelopmentPlan.objects.select_for_update().get(pk=goal.plan_id)
    goal = DevelopmentGoal.objects.select_for_update().get(pk=goal.pk, plan=plan)
    reviewer = require_manager(actor, plan)
    if not isinstance(comment, str):
        raise ValidationError({'comment': 'Комментарий должен быть строкой'})
    if plan.archived_at or plan.status != 'active':
        raise ValidationError('Оценивать можно только утверждённый план')
    if result not in ('achieved','partial','not_achieved'):
        raise ValidationError({'result': 'Недопустимая оценка'})
    evaluation = GoalEvaluation.objects.create(goal=goal, evaluator=reviewer, result=result, comment=comment)
    record_event(actor, "idp_goal_evaluated", "idp_goal", goal.pk, source_id=evaluation.pk)
    return evaluation

@transaction.atomic
def complete(plan_id, actor):
    plan = DevelopmentPlan.objects.select_for_update(of=('self',)).select_related('employee__manager').get(pk=plan_id)
    require_manager(actor, plan)
    if plan.archived_at or plan.status != 'active' or plan.period_end > timezone.localdate():
        raise ValidationError('Завершить можно только активный план после окончания периода')
    if any(not g.evaluations.exists() for g in plan.goals.all()):
        raise ValidationError('Не все цели оценены руководителем')
    old_status = plan.status
    plan.status = 'completed'
    plan.save(update_fields=['status', 'updated_at'])
    PlanStatusEvent.objects.create(plan=plan, actor=actor.employee, from_status=old_status, to_status=plan.status)
    record_event(actor, "idp_status_changed", "idp_plan", plan.pk, before=old_status, after=plan.status)
    return plan

@transaction.atomic
def update_activity(activity_id, actor, *, status, progress, comment='', result_summary=''):
    from .models import DevelopmentActivity, ActivityProgressEvent
    activity = DevelopmentActivity.objects.select_for_update(of=('self',)).select_related('goal__plan__employee', 'responsible').get(pk=activity_id)
    plan = activity.goal.plan
    if plan.archived_at or plan.status != 'active':
        raise ValidationError('Обновлять выполнение можно только в действующем утверждённом ИПР')
    if plan.pair_id:
        raise ValidationError("Отправьте задание пары на проверку наставнику.")
    permitted = plan.employee.user_id == actor.pk or (activity.responsible_id and activity.responsible.user_id == actor.pk)
    if not permitted:
        raise PermissionDenied('Можно обновлять только собственные мероприятия или назначенные вам')
    if status not in ('planned', 'in_progress', 'completed'):
        raise ValidationError({'status': 'Неизвестное состояние мероприятия'})
    transitions = {'planned': ('in_progress', 'completed'), 'in_progress': ('completed',), 'completed': ()}
    if status != activity.status and status not in transitions.get(activity.status, ()):
        raise ValidationError({'status': 'Недопустимый переход состояния мероприятия'})
    if type(progress) is not int or not 0 <= progress <= 100:
        raise ValidationError({'progress': 'Процент выполнения должен быть целым числом 0–100'})
    if progress < activity.progress:
        raise ValidationError({'progress': 'Прогресс нельзя уменьшать'})
    if status == 'completed' and (progress != 100 or not isinstance(result_summary, str) or not result_summary.strip()):
        raise ValidationError('Завершение требует 100% и описания результата')
    if status != 'completed' and progress == 100:
        raise ValidationError({'progress': '100% допускается только для завершённого мероприятия'})
    if not isinstance(comment, str):
        raise ValidationError({'comment': 'Комментарий должен быть строкой'})
    if status == activity.status and progress == activity.progress and not comment.strip():
        raise ValidationError('Не указаны изменения или комментарий')
    previous = activity.status
    activity.status = status
    activity.progress = progress
    if status == 'completed':
        activity.result_summary = result_summary.strip()
        activity.completed_at = timezone.now()
    activity.save(update_fields=['status', 'progress', 'result_summary', 'completed_at'])
    ActivityProgressEvent.objects.create(activity=activity, actor=actor.employee, from_status=previous, to_status=status, progress=progress, comment=comment)
    record_event(actor, "idp_activity_progress", "idp_activity", activity.pk, before=previous, after=status)
    return activity

@transaction.atomic
def archive(plan_id, actor):
    plan = DevelopmentPlan.objects.select_for_update(of=('self',)).select_related('employee').get(pk=plan_id)
    if plan.archived_at:
        raise ValidationError('План уже архивирован')
    if plan.pair_id and plan.status == 'draft':
        raise ValidationError("Черновик ИПР редактируется в карточке пары.")
    if plan.status not in ('draft', 'completed'):
        raise ValidationError('Архивировать можно только черновик или завершённый план')
    employee = getattr(actor, 'employee', None)
    owner = (has_role(actor, 'mentor') and pair_mentor(actor, plan)) if plan.pair_id else plan.employee.user_id == actor.pk
    if not actor.is_active or employee is None or not (owner or has_role(actor, 'hr', 'admin')):
        raise PermissionDenied('Недостаточно прав для архивирования плана')
    plan.archived_at = timezone.now()
    PlanStatusEvent.objects.create(plan=plan, actor=actor.employee, from_status=plan.status, to_status=plan.status, comment='Архивирование')
    plan.save(update_fields=['archived_at', 'updated_at'])
    record_event(actor, "idp_archived", "idp_plan", plan.pk)
    return plan
