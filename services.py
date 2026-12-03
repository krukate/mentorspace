from apps.audit.services import record_event
from django.db import models, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError, PermissionDenied, APIException
from apps.accounts.permissions import has_role
from .events import record_mentoring_event
from .models import MentorProfile, MentoringPair, MentoringProgram, ProgramParticipant, TaskSubmission, TaskReview, PairStage

class Conflict(APIException):
    status_code = 409
    default_detail = 'Конфликт текущего состояния'
    default_code = 'conflict'

def can_manage(actor, mentee):
    return has_role(actor, 'hr', 'admin') or (has_role(actor, 'manager') and mentee.manager_id is not None and mentee.manager.user_id == actor.pk)

def can_view_pair(actor, pair):
    if pair.status == 'planned':
        return has_role(actor, 'hr', 'admin')
    return actor.is_authenticated and actor.is_active and (pair.mentor.user_id == actor.pk or pair.mentee.user_id == actor.pk or can_manage(actor, pair.mentee))

@transaction.atomic
def assign_pair(program, mentor, mentee, actor, *, draft_id=None, publish_at=None, immediate=False):
    # Lock program before mentor profile: concurrent finish and assignment serialize.
    program = MentoringProgram.objects.select_for_update().get(pk=program.pk)
    if not can_manage(actor, mentee):
        raise PermissionDenied('Нет права назначать наставника')
    if not mentor.user.is_active or not mentee.user.is_active:
        raise ValidationError("Назначать можно только сотрудников с активной учётной записью.")
    if mentor.pk == mentee.pk:
        raise ValidationError('Нельзя назначить себя наставником')
    if publish_at is not None:
        if program.publish_pairs_at or publish_at <= timezone.now() or not has_role(actor, 'hr', 'admin'):
            raise ValidationError('Укажите будущий срок для программы без расписания.')
        program.publish_pairs_at = publish_at
        program.save(update_fields=['publish_pairs_at'])
    scheduled = bool(program.publish_pairs_at and not immediate)
    if scheduled and (program.publish_pairs_at <= timezone.now() or not has_role(actor, 'hr', 'admin')):
        raise ValidationError('Срок распределения истёк или недостаточно прав.')
    if program.status != 'active' and not (scheduled and program.status == 'draft'):
        raise ValidationError('Программа не принимает назначения')
    profile = MentorProfile.objects.select_for_update().filter(employee=mentor).first()
    if profile is None or not profile.is_available or profile.capacity == 0:
        raise Conflict('Наставник недоступен')
    occupied = MentoringPair.objects.filter(status__in=('active', 'planned')).exclude(pk=draft_id)
    if occupied.filter(program=program, mentee=mentee).exists():
        raise Conflict('У наставляемого уже есть активная пара в программе')
    if occupied.filter(mentor=mentor).count() >= profile.capacity:
        raise Conflict('Превышена допустимая нагрузка наставника')
    actor_employee = getattr(actor, 'employee', None)
    if not actor_employee:
        raise ValidationError('У назначающего нет профиля сотрудника')
    if ProgramParticipant.objects.filter(program=program).filter(
        models.Q(employee=mentor, role='mentor') | models.Q(employee=mentee, role='mentee')
    ).exclude(status='active').exists():
        raise ValidationError("Участие сотрудника в этой программе завершено.")
    if scheduled:
        if draft_id:
            pair = MentoringPair.objects.select_for_update().get(pk=draft_id, program=program)
            if pair.status != 'planned':
                raise Conflict('Редактировать можно только черновик.')
            pair.mentor, pair.mentee = mentor, mentee
            pair.save(update_fields=['mentor', 'mentee'])
            from apps.idp.models import DevelopmentPlan
            DevelopmentPlan.objects.filter(pair=pair, status='draft').update(employee=mentee)
            return pair
        return MentoringPair.objects.create(program=program, mentor=mentor, mentee=mentee,
                                           assigned_by=actor_employee, status='planned')
    if draft_id:
        raise Conflict('Редактировать можно только до публикации.')
    pair = MentoringPair.objects.create(program=program, mentor=mentor, mentee=mentee, assigned_by=actor_employee)
    activate_pair(pair)
    return pair


def activate_pair(pair):
    program, mentor, mentee = pair.program, pair.mentor, pair.mentee
    for employee, role in ((mentor, "mentor"), (mentee, "mentee")):
        participant, created = ProgramParticipant.objects.get_or_create(program=program, employee=employee, role=role)
        if created:
            record_event(pair.assigned_by.user, "participant_created", "program_participant", participant.pk)
        if participant.status != "active":
            raise ValidationError("Участие сотрудника в этой программе завершено.")
    if pair.status == 'planned':
        pair.status = 'active'
        pair.started_at = timezone.now()
        pair.save(update_fields=['status', 'started_at'])
    PairStage.objects.bulk_create([PairStage(pair=pair, stage=stage) for stage in program.stages.all()])
    record_mentoring_event(actor=pair.assigned_by,program=program,pair=pair,event_type='pair_assigned',details={'mentor_id': mentor.pk, 'mentee_id':mentee.pk})
    return pair

@transaction.atomic
def end_pair(pair_id, actor, reason):
    pair = MentoringPair.objects.select_for_update(of=('self',)).select_related('mentee__manager').get(pk=pair_id)
    if not can_manage(actor, pair.mentee):
        raise PermissionDenied()
    if not isinstance(reason, str) or pair.status != 'active' or not reason.strip():
        raise ValidationError('Требуется активная пара и причина завершения')
    pair.status = 'completed'
    pair.ended_at = timezone.now()
    pair.end_reason = reason
    pair.save(update_fields=['status','ended_at','end_reason'])
    record_mentoring_event(actor=actor.employee,program=pair.program,pair=pair,event_type='pair_completed',details={'reason':reason})
    return pair

@transaction.atomic
def replace_pair(pair_id, mentor, actor, reason):
    # Identical lock order as assign_pair (program, mentor profile).
    program_id = MentoringPair.objects.values_list('program_id', flat=True).get(pk=pair_id)
    MentoringProgram.objects.select_for_update().get(pk=program_id)
    MentorProfile.objects.select_for_update().filter(employee=mentor).first()
    old = MentoringPair.objects.select_for_update(of=('self',)).select_related('program','mentee__manager').get(pk=pair_id)
    if old.status != 'active':
        raise Conflict('Пара уже не активна')
    # Validate availability before ending old pair; capacity check includes all active pairs.
    if mentor.pk == old.mentor_id:
        raise ValidationError('Укажите другого наставника')
    end_pair(old.pk, actor, reason)
    replacement = assign_pair(old.program, mentor, old.mentee, actor, immediate=True)
    record_event(actor, "pair_mentor_replaced", "pair", old.pk, source_id=replacement.pk)
    return replacement

@transaction.atomic
def submit_task(task, actor, result):
    from .models import MentoringTask
    task = MentoringTask.objects.select_for_update(of=('self',)).select_related('pair__mentee').get(pk=task.pk)
    if task.pair.mentee.user_id != actor.pk or task.pair.status != 'active':
        raise PermissionDenied()
    if not isinstance(result, str) or not result.strip() or task.status not in ('assigned','revision'):
        raise ValidationError('Задание не ожидает сдачи или результат пуст')
    attempt_no = (task.submissions.order_by('-attempt_no').values_list('attempt_no', flat=True).first() or 0) + 1
    submission = TaskSubmission.objects.create(task=task, submitted_by=task.pair.mentee, result_text=result, attempt_no=attempt_no)
    task.status = 'review'
    task.save(update_fields=['status'])
    record_mentoring_event(actor=task.pair.mentee,program=task.pair.program,pair=task.pair,event_type='task_submitted',details={'task_id':task.pk,'attempt':attempt_no})
    return submission

@transaction.atomic
def review_submission(submission, actor, accepted, comment=''):
    from .models import MentoringTask
    task = MentoringTask.objects.select_for_update(of=('self',)).select_related('pair__mentor').get(pk=submission.task_id)
    submission = TaskSubmission.objects.get(pk=submission.pk, task=task)
    if task.pair.mentor.user_id != actor.pk or task.pair.status != 'active':
        raise PermissionDenied()
    if task.status != 'review' or task.submissions.order_by('-attempt_no').first().pk != submission.pk:
        raise Conflict('Попытка не ожидает проверки')
    if TaskReview.objects.filter(submission=submission).exists():
        raise Conflict('Эта попытка уже проверена')
    if not isinstance(comment,str):
        raise ValidationError({'comment':'Комментарий должен быть строкой'})
    if not accepted and not comment.strip():
        raise ValidationError({'comment': 'Укажите причину возврата'})
    review = TaskReview.objects.create(submission=submission, reviewer=task.pair.mentor, accepted=accepted, comment=comment)
    if accepted and task.activity_id and task.activity.goal.plan.pair_id == task.pair_id:
        from apps.idp.models import ActivityProgressEvent
        activity = task.activity
        previous = activity.status
        activity.status, activity.progress = 'completed', 100
        activity.result_summary, activity.completed_at = submission.result_text, timezone.now()
        activity.save(update_fields=['status', 'progress', 'result_summary', 'completed_at'])
        ActivityProgressEvent.objects.create(activity=activity, actor=actor.employee, from_status=previous,
                                            to_status='completed', progress=100, comment=comment)
    task.status = 'completed' if accepted else 'revision'
    task.save(update_fields=['status'])
    record_mentoring_event(actor=task.pair.mentor,program=task.pair.program,pair=task.pair,event_type='task_reviewed',details={'task_id':task.pk,'submission_id':submission.pk,'accepted':accepted})
    return review

@transaction.atomic
def change_program(program_id, actor, action):
    from .models import MentoringProgram
    program = MentoringProgram.objects.select_for_update().get(pk=program_id)
    if not has_role(actor, 'hr','admin'):
        raise PermissionDenied()
    transitions = {'start': (('draft',),'active'), 'finish': (('active',),'completed'), 'cancel': (('draft','active'),'cancelled')}
    if action not in transitions:
        raise ValidationError('Неизвестный переход программы')
    allowed, after = transitions[action]
    before = program.status
    if before not in allowed:
        raise Conflict(f'Нельзя выполнить {action} из статуса {before}')
    if action in ('finish','cancel') and program.pairs.filter(status__in=('planned','active')).exists():
        raise Conflict('Сначала завершите активные пары')
    program.status = after
    if action == 'finish':
        program.finished_at = timezone.now()
    program.save(update_fields=['status','finished_at'])
    record_mentoring_event(actor=actor.employee,program=program,event_type='program_'+action,details={'from':before,'to':after})
    return program

@transaction.atomic
def update_pair_stage(pair, stage, actor, new_status):
    if pair.mentor.user_id != actor.pk or pair.status != 'active':
        raise PermissionDenied()
    stage = PairStage.objects.select_for_update(of=('self',)).select_related('stage').get(pk=stage.pk)
    if stage.pair_id != pair.pk or stage.stage.program_id != pair.program_id:
        raise ValidationError('Этап не принадлежит программе пары')
    transitions = {'pending':'in_progress','in_progress':'completed'}
    if transitions.get(stage.status) != new_status:
        raise Conflict('Некорректный переход этапа пары')
    previous = stage.status
    stage.status = new_status
    if new_status == 'completed': stage.completed_at = timezone.now()
    stage.save(update_fields=['status','completed_at'])
    record_mentoring_event(actor=actor.employee,program=pair.program,pair=pair,event_type='stage_changed',details={'stage_id':stage.pk,'from':previous,'to':new_status})
    return stage

@transaction.atomic
def cancel_task(task_id, actor, reason):
    from .models import MentoringTask
    task = MentoringTask.objects.select_for_update(of=('self',)).select_related('pair__mentor').get(pk=task_id)
    if task.pair.mentor.user_id != actor.pk or task.pair.status != 'active':
        raise PermissionDenied()
    if task.status not in ('assigned', 'revision'):
        raise Conflict('Отменить можно только назначенное или возвращённое задание')
    if not isinstance(reason,str) or not reason.strip():
        raise ValidationError({'reason': 'Укажите причину отмены задания'})
    task.status = 'cancelled'
    task.save(update_fields=['status'])
    record_mentoring_event(actor=actor.employee,program=task.pair.program,pair=task.pair,event_type='task_cancelled',details={'task_id':task.pk,'reason':reason})
    return task


def pair_task_link_options(pair):
    from django.db.models import Q
    from apps.idp.models import DevelopmentActivity, DevelopmentGoal
    from .models import MentoringTask

    approved = DevelopmentGoal.objects.filter(
        plan__employee_id=pair.mentee_id, plan__status="active", plan__archived_at__isnull=True,
    )
    approved = approved.filter(Q(plan__pair=pair) | Q(plan__pair__isnull=True))
    linked = MentoringTask.objects.filter(pair=pair)
    activities = DevelopmentActivity.objects.filter(goal__in=approved).filter(
        Q(goal__plan__pair=pair) | Q(goal__share_with_mentor=True) | Q(pk__in=linked.values("activity_id")),
    )
    goals = approved.filter(
        Q(plan__pair=pair) | Q(share_with_mentor=True) | Q(pk__in=linked.values("goal_id")) | Q(pk__in=linked.values("activity__goal_id")),
    )
    return goals, activities
