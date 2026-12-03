from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import HasAnyRole
from apps.audit.services import record_event
from apps.communications.services import notify
from apps.mentoring.models import MentoringTask
from apps.mentoring.views import visible_pairs
from .recipients import hr_recipients
from .models import SurveyAssignment, SurveyTemplate


def feedback_state(assignments, viewer_id):
    entries = []
    for assignment in assignments:
        if assignment.status == 'cancelled':
            continue
        mine = assignment.respondent_id == viewer_id
        submission = getattr(assignment, "submission", None)
        scores = [] if not mine or not submission else [
            {"question": answer.question.question_text, "value": answer.numeric_answer, "max": answer.question.scale_max}
            for answer in submission.answers.select_related("question").filter(question__answer_type="scale")
        ]
        entries.append({
            'scores': scores,
            'task': assignment.feedback_task_id,
            'role': assignment.template.feedback_role,
            'title': assignment.template.title,
            'status': assignment.status,
            'assignment': assignment.pk if mine else None,
            'template': assignment.template_id if mine else None,
            'response': submission.pk if submission and mine else None,
        })
    return entries


class PairFeedbackList(APIView):
    def get(self, request, pair_id):
        pair = get_object_or_404(visible_pairs(request.user), pk=pair_id)
        assignments = SurveyAssignment.objects.filter(pair=pair, feedback_task__isnull=False).select_related('template', 'submission')
        employee = getattr(request.user, 'employee', None)
        return Response(feedback_state(assignments, getattr(employee, 'pk', None)))


class PublishTaskFeedback(APIView):
    permission_classes = (HasAnyRole,)
    allowed_roles = ('hr', 'admin')

    @transaction.atomic
    def post(self, request, task_id):
        task = get_object_or_404(MentoringTask.objects.select_for_update(of=('self',)).select_related(
            'pair__mentor__user', 'pair__mentee__user',
        ), pk=task_id, pair__in=visible_pairs(request.user))
        if task.status != 'completed':
            raise ValidationError('Обратную связь можно назначить после принятия задания.')
        actor = getattr(request.user, 'employee', None)
        if actor is None:
            raise PermissionDenied('Требуется профиль сотрудника.')
        pair = task.pair
        templates = {
            template.feedback_role: template
            for template in SurveyTemplate.objects.filter(feedback_role__in=('mentee', 'mentor'), is_active=True)
        }
        if len(templates) != 2:
            raise ValidationError('Шаблоны обратной связи недоступны.')
        current = task.feedback_assignments.exclude(status='cancelled')
        existing = set(current.values_list('respondent_id', flat=True))
        for role, recipient in (('mentee', pair.mentee), ('mentor', pair.mentor)):
            if recipient.pk in existing:
                continue
            if not recipient.user.is_active:
                raise ValidationError('Для отправки анкет обе учётные записи должны быть активны.')
            assignment = SurveyAssignment.objects.create(
                template=templates[role], respondent=recipient, assigned_by=actor,
                program_id=pair.program_id, pair=pair, feedback_task=task, phase='baseline',
                starts_at=timezone.now(),
            )
            assignment.result_recipients.set(hr_recipients())
            notify(recipient.pk, 'survey_assigned', assignment.pk, 'Назначена анкета обратной связи', '/surveys')
            record_event(request.user, 'survey_assigned', 'survey_assignment', assignment.pk)
        return Response(feedback_state(current.select_related('template', 'submission'), actor.pk))
