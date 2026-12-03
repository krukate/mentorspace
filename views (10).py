"""Stage 06: object-scoped visibility, immutable methodology, atomic submissions."""
from apps.audit.services import record_event
from apps.communications.services import notify
from django.db import transaction
from django.db.models import Q, Count, Exists, OuterRef
from django.shortcuts import get_object_or_404
from django.utils import timezone
from apps.accounts.models import Employee
from rest_framework import generics, permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.accounts.permissions import HasAnyRole, has_role
from apps.mentoring.models import MentoringPair, MentoringProgram, ProgramParticipant
from .models import SurveyTemplate, SurveyQuestion, SurveyResponse, SurveyAnswer, SurveyAssignment, SurveyAccessGrant
from .serializers import TemplateSerializer, QuestionSerializer, ResponseReadSerializer, ResponseInputSerializer, AssignmentSerializer, AccessGrantSerializer
from .recipients import survey_mentees, hr_recipients


def staff(user):
    return has_role(user,'hr','admin')


def actor_employee(user):
    return getattr(user, 'employee', None)


def is_mentor(user):
    employee = actor_employee(user)
    return bool(employee and has_role(user, 'mentor'))


def can_manage_template(user, template):
    return template.feedback_role is None and (
        staff(user) or (is_mentor(user) and template.created_by_id == getattr(actor_employee(user), 'pk', None))
    )


def visible_template_queryset(user):
    qs = SurveyTemplate.objects.annotate(
        question_count=Count('questions', distinct=True),
        used=Exists(SurveyResponse.objects.filter(template=OuterRef('pk'))) | Exists(SurveyAssignment.objects.filter(template=OuterRef('pk'))),
    ).order_by('-pk')
    if staff(user): return qs
    employee = actor_employee(user)
    if employee is None: return qs.none()
    available = Q(created_by=employee) | Q(assignments__respondent=employee)
    if has_role(user, 'mentor') or is_mentor(user):
        available |= Q(created_by__user__groups__name__in=['hr','admin']) | Q(created_by__isnull=True)
    return qs.filter(available).filter(
        Q(feedback_role__isnull=True) | Q(assignments__respondent=employee),
    ).distinct()


def has_answer_grant(user, response):
    employee = actor_employee(user)
    if not employee or response.template.feedback_role is not None: return False
    now = timezone.now()
    grants = SurveyAccessGrant.objects.filter(
        grantee=employee, respondent=response.respondent, can_view_answers=True,
        revoked_at__isnull=True,
    ).filter(Q(expires_at__isnull=True) | Q(expires_at__gt=now))
    return grants.filter(
        (Q(program__isnull=True) | Q(program_id=response.program_id)) &
        (Q(pair__isnull=True) | Q(pair_id=response.pair_id))
    ).exists()


def visible_response_filter(user):
    employee = actor_employee(user)
    if employee is None: return Q(pk__in=[])
    now = timezone.now()
    grants = SurveyAccessGrant.objects.filter(grantee=employee,can_view_answers=True,revoked_at__isnull=True).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=now)
    )
    grant_q = Q(pk__in=[])
    for grant in grants.values('respondent_id','program_id','pair_id'):
        clause = Q(respondent_id=grant['respondent_id'])
        if grant['program_id'] is not None: clause &= Q(program_id=grant['program_id'])
        if grant['pair_id'] is not None: clause &= Q(pair_id=grant['pair_id'])
        grant_q |= clause
    standard = Q(assignment__mentor_only=False) | Q(assignment__isnull=True)
    own_or_granted = Q(respondent=employee) | (grant_q & Q(template__feedback_role__isnull=True))
    return ((standard & own_or_granted) | Q(assignment__result_recipients=employee) |
            Q(assignment__mentor_only=True, assignment__assigned_by=employee))


def check_context(user, employee, program_id, pair_id):
    """A submission may be general or bound to the respondent's actual involvement."""
    if pair_id is not None:
        pair = get_object_or_404(MentoringPair, pk=pair_id)
        if employee.pk not in (pair.mentor_id,pair.mentee_id):
            raise PermissionDenied('Вы не являетесь участником этой пары')
        if program_id is not None and pair.program_id != program_id:
            raise ValidationError({'pair':'Пара не относится к указанной программе'})
        if program_id is None: program_id = pair.program_id
    if program_id is not None:
        get_object_or_404(MentoringProgram,pk=program_id)
        if not (ProgramParticipant.objects.filter(program_id=program_id,employee=employee).exists() or MentoringPair.objects.filter(program_id=program_id).filter(Q(mentor=employee)|Q(mentee=employee)).exists()):
            raise PermissionDenied('Вы не участвуете в выбранной программе')
    return program_id


class StaffOnlyWrite(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.method in permissions.SAFE_METHODS or staff(request.user) or is_mentor(request.user)


class TemplateList(generics.ListCreateAPIView):
    permission_classes = (permissions.IsAuthenticated, StaffOnlyWrite)
    serializer_class = TemplateSerializer
    def get_queryset(self): return visible_template_queryset(self.request.user).filter(feedback_role__isnull=True)

    def perform_create(self, serializer):
        employee = actor_employee(self.request.user)
        if not employee: raise PermissionDenied('Нужен профиль сотрудника')
        serializer.save(created_by=employee)


class TemplateDetail(generics.RetrieveUpdateAPIView):
    permission_classes = (permissions.IsAuthenticated, StaffOnlyWrite)
    serializer_class = TemplateSerializer
    http_method_names = ('get','patch','head','options')
    def get_queryset(self): return visible_template_queryset(self.request.user)

    @transaction.atomic
    def perform_update(self, serializer):
        template = SurveyTemplate.objects.select_for_update().get(pk=serializer.instance.pk)
        if not can_manage_template(self.request.user, template): raise PermissionDenied('Недостаточно прав')
        attrs = serializer.validated_data
        if (template.responses.exists() or template.assignments.exists()) and any(field in attrs and getattr(template,field)!=attrs[field] for field in ('title','target_role','purpose')):
            raise ValidationError('Использованный шаблон нельзя изменять: создайте новый; можно только отключить анкету')
        serializer.instance = template
        serializer.save()


class QuestionList(generics.ListCreateAPIView):
    permission_classes = (permissions.IsAuthenticated,StaffOnlyWrite)
    serializer_class = QuestionSerializer
    pagination_class = None

    def get_template(self):
        return get_object_or_404(visible_template_queryset(self.request.user),pk=self.kwargs['template_id'])

    def get_queryset(self): return SurveyQuestion.objects.filter(template=self.get_template())

    @transaction.atomic
    def perform_create(self,serializer):
        template = get_object_or_404(SurveyTemplate.objects.select_for_update(), pk=self.kwargs['template_id'])
        if not can_manage_template(self.request.user,template): raise PermissionDenied('Недостаточно прав')
        if template.responses.exists() or template.assignments.exists(): raise ValidationError('После назначения методика заблокирована')
        serializer.save(template=template)


class QuestionDetail(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = (permissions.IsAuthenticated,StaffOnlyWrite)
    serializer_class = QuestionSerializer
    http_method_names = ('get','patch','delete','head','options')
    def get_queryset(self):
        return SurveyQuestion.objects.filter(template__in=visible_template_queryset(self.request.user),template_id=self.kwargs['template_id'])

    def guard(self):
        template = get_object_or_404(SurveyTemplate.objects.select_for_update(),pk=self.kwargs['template_id'])
        if not can_manage_template(self.request.user,template): raise PermissionDenied('Недостаточно прав')
        if template.responses.exists() or template.assignments.exists(): raise ValidationError('Методика уже используется. Создайте новую анкету')
        return template

    @transaction.atomic
    def perform_update(self, serializer):
        self.guard()
        serializer.save()

    @transaction.atomic
    def perform_destroy(self, instance):
        self.guard()
        instance.delete()


def visible_responses(user):
    qs = SurveyResponse.objects.select_related('template','respondent','program','pair__mentor','pair__mentee').prefetch_related('answers__question')
    return qs.filter(visible_response_filter(user)).distinct()


class ResponseList(generics.ListCreateAPIView):
    permission_classes = (permissions.IsAuthenticated,)
    def get_serializer_class(self):
        return ResponseInputSerializer if self.request.method == 'POST' else ResponseReadSerializer

    def get_queryset(self): return visible_responses(self.request.user)

    def create(self,request,*args,**kwargs):
        if any(key in request.data for key in ('respondent','respondent_id','submitted_at')):
            raise ValidationError({'respondent':'Заполнять можно только назначенную лично вам анкету'})
        employee = actor_employee(request.user)
        if employee is None: raise PermissionDenied('У вашей учётной записи нет профиля сотрудника')
        serializer = ResponseInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        with transaction.atomic():
            assignment = get_object_or_404(SurveyAssignment.objects.select_for_update(),pk=values['assignment'],respondent=employee)
            if assignment.status != 'pending':
                raise ValidationError({'assignment':'Назначение уже завершено или отменено'})
            now = timezone.now()
            if assignment.starts_at and now < assignment.starts_at:
                raise ValidationError({'assignment':'Период заполнения анкеты ещё не начался'})
            if assignment.due_at and now > assignment.due_at:
                raise ValidationError({'assignment':'Период заполнения анкеты завершён'})
            template = SurveyTemplate.objects.select_for_update().get(pk=assignment.template_id)
            serializer = ResponseInputSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            values = serializer.validated_data
            if not template.is_active: raise ValidationError({'template':'Шаблон отключён'})
            if (assignment.template_id != values['template'].pk or assignment.phase != values['phase'] or
                assignment.program_id != values.get('program') or assignment.pair_id != values.get('pair')):
                raise ValidationError({'assignment':'Параметры анкеты должны совпадать с назначением'})
            program_id = check_context(request.user,employee,assignment.program_id,assignment.pair_id)
            if program_id != assignment.program_id:
                raise ValidationError({'program':'Некорректная программа'})
            if assignment.phase == 'followup' and not SurveyResponse.objects.filter(
                template=template,respondent=employee,program_id=program_id,
                pair_id=assignment.pair_id,phase='baseline',
            ).exists():
                raise ValidationError({'phase':'Нет первичной диагностики по этому контексту'})
            response = SurveyResponse.objects.create(
                template=template,respondent=employee,program_id=assignment.program_id,
                pair_id=assignment.pair_id,phase=assignment.phase,assignment=assignment,
            )
            SurveyAnswer.objects.bulk_create([
                SurveyAnswer(response=response,question_id=a['question'],numeric_answer=a.get('numeric_answer'),text_answer=a.get('text_answer'))
                for a in values['answers']
            ])
            recipients = assignment.result_recipients.filter(user__is_active=True)
            for recipient_id in recipients.values_list('pk', flat=True):
                notify(recipient_id, 'survey_completed', response.pk, f'Заполнена анкета «{template.title}»'[:160],
                       f'/surveys/results/{response.pk}')
            assignment.status='completed' 
            assignment.completed_at=timezone.now()
            assignment.save(update_fields=['status','completed_at'])
        if assignment.mentor_only:
            return Response({'submitted': True}, status=status.HTTP_201_CREATED)
        return Response(ResponseReadSerializer(response).data,status=status.HTTP_201_CREATED)


class ResponseDetail(generics.RetrieveAPIView):
    permission_classes = (permissions.IsAuthenticated,)
    serializer_class = ResponseReadSerializer
    def get_queryset(self): return visible_responses(self.request.user)


class SurveyComparison(APIView):
    """Compare oldest baseline with latest followup in an exact, authorized context.

    A baseline may be repeated: its first measurement is the stable reference.
    Subsequent followups are append-only: the latest is the current measurement.
    A pair context is never silently merged with a program-only context.
    """
    permission_classes = (permissions.IsAuthenticated,)

    def get(self, request):
        from decimal import Decimal
        from apps.accounts.models import Employee

        params = {}
        for key in ('employee_id', 'template_id', 'program_id', 'pair_id', 'baseline_id', 'followup_id'):
            raw = request.query_params.get(key)
            if raw not in (None, ''):
                try:
                    number = int(raw)
                    if number <= 0 or str(number) != raw.strip(): raise ValueError
                except (ValueError, TypeError):
                    raise ValidationError({key:'Укажите положительное целое число'})
                params[key] = number
        for required in ('employee_id', 'template_id'):
            if required not in params:
                raise ValidationError({required:'Обязательный параметр'})
        employee_id = params['employee_id']
        if not Employee.objects.filter(pk=employee_id).exists():
            raise PermissionDenied('Нет доступа к результатам сотрудника')
        if not (actor_employee(request.user) and actor_employee(request.user).pk == employee_id) and not visible_responses(request.user).filter(respondent_id=employee_id).exists():
            raise PermissionDenied('Нет разрешения на просмотр ответов сотрудника')
        qs = visible_responses(request.user).filter(
            respondent_id=employee_id, template_id=params['template_id'],
            program_id=params.get('program_id'), pair_id=params.get('pair_id'),
        )
        # A caller specifying pair must supply the matching program as well.
        if 'pair_id' in params:
            pair = get_object_or_404(MentoringPair, pk=params['pair_id'])
            if pair.program_id != params.get('program_id'):
                raise ValidationError({'pair_id':'Укажите программу, соответствующую паре'})
        baseline_qs = qs.filter(phase='baseline').order_by('submitted_at','pk')
        followup_qs = qs.filter(phase='followup').order_by('-submitted_at','-pk')
        baseline = baseline_qs.first()
        followup = followup_qs.first()
        if 'baseline_id' in params:
            baseline = get_object_or_404(baseline_qs,pk=params['baseline_id'])
        if 'followup_id' in params:
            followup = get_object_or_404(followup_qs,pk=params['followup_id'])
        data = {
            'employee_id':employee_id, 'template_id':params['template_id'],
            'program_id':params.get('program_id'), 'pair_id':params.get('pair_id'),
            'baseline_id':baseline.pk if baseline else None,
            'followup_id':followup.pk if followup else None,
            'baseline_count':baseline_qs.count(), 'followup_count':followup_qs.count(),
            'status':'ready' if baseline and followup else ('missing_baseline' if not baseline else 'missing_followup'),
            'numeric':[], 'text':[], 'numeric_count':0,
            'average_baseline':None, 'average_followup':None, 'average_delta':None,
        }
        if baseline and followup:
            original = {a.question_id:a for a in baseline.answers.all()}
            newer = {a.question_id:a for a in followup.answers.all()}
            compatible_scales = set()
            for question in SurveyQuestion.objects.filter(template_id=params['template_id']).order_by('position','pk'):
                a,b = original.get(question.pk), newer.get(question.pk)
                if a is None or b is None: continue
                if question.answer_type == 'text':
                    data['text'].append({'question_id':question.pk,'question_text':question.question_text,
                                         'baseline':a.text_answer,'followup':b.text_answer})
                elif a.numeric_answer is not None and b.numeric_answer is not None:
                    delta = b.numeric_answer-a.numeric_answer
                    data['numeric'].append({'question_id':question.pk,'question_text':question.question_text,
                        'answer_type':question.answer_type,'scale_min':question.scale_min,'scale_max':question.scale_max,
                        'baseline':str(a.numeric_answer),'followup':str(b.numeric_answer),
                        'delta':str(delta),'direction':'increase' if delta>0 else 'decrease' if delta<0 else 'unchanged'})
                    compatible_scales.add((question.answer_type,question.scale_min,question.scale_max))
            data['numeric_count'] = len(data['numeric'])
            # Mixing raw numeric questions or different scales makes a mean misleading.
            if data['numeric'] and len(compatible_scales)==1 and next(iter(compatible_scales))[0]=='scale':
                n=Decimal(len(data['numeric']))
                data['average_baseline']=str(sum(Decimal(item['baseline']) for item in data['numeric'])/n)
                data['average_followup']=str(sum(Decimal(item['followup']) for item in data['numeric'])/n)
                data['average_delta']=str(sum(Decimal(item['delta']) for item in data['numeric'])/n)
        return Response(data)


class AssignmentList(generics.ListCreateAPIView):
    permission_classes = (permissions.IsAuthenticated,)
    serializer_class = AssignmentSerializer

    def get_queryset(self):
        employee = actor_employee(self.request.user)
        if employee is None: return SurveyAssignment.objects.none()
        qs = SurveyAssignment.objects.select_related('template','respondent','assigned_by','program')
        if staff(self.request.user): return qs
        return qs.filter(Q(respondent=employee) | Q(assigned_by=employee)).distinct()

    @transaction.atomic
    def perform_create(self, serializer):
        user = self.request.user
        actor = actor_employee(user)
        if not actor: raise PermissionDenied('Нужен профиль сотрудника')
        values = serializer.validated_data
        template, respondent = values['template'], values['respondent']
        # Prevent concurrent methodology changes while a questionnaire is assigned.
        template = SurveyTemplate.objects.select_for_update().get(pk=template.pk)
        if not visible_template_queryset(user).filter(pk=template.pk).exists():
            raise PermissionDenied("Шаблон недоступен")
        if template.feedback_role is not None:
            raise ValidationError('Этот шаблон назначается из карточки пары.')
        pair = values.get('pair')
        program = values.get('program')
        if not staff(user):
            if not has_role(user, 'mentor'):
                raise PermissionDenied('Назначать анкеты может HR, администратор или наставник')
            if values.get('result_recipients'):
                raise PermissionDenied('Ответы получает только назначивший наставник')
            if pair and (pair.mentor_id != actor.pk or pair.mentee_id != respondent.pk or pair.status != 'active'):
                raise PermissionDenied('Выберите пару с этим наставляемым')
            if not survey_mentees(actor, program).filter(pk=respondent.pk).exists():
                raise PermissionDenied('Наставник может назначить анкету только своему действующему наставляемому')
            if not (template.created_by_id == actor.pk or template.created_by_id is None or template.created_by.user.groups.filter(name__in=['hr','admin']).exists()):
                raise PermissionDenied('Шаблон другого наставника недоступен')
        if not template.is_active:
            raise ValidationError({'template':'Шаблон отключён'})
        if not template.questions.exists():
            raise ValidationError({'template':'Анкета должна быть активной и содержать вопросы'})
        if pair:
            if program is None or pair.program_id != program.pk:
                raise ValidationError({'pair':'Укажите программу этой пары'})
            if respondent.pk not in (pair.mentor_id,pair.mentee_id):
                raise ValidationError({'respondent':'Сотрудник не состоит в выбранной паре'})
        elif program and not (ProgramParticipant.objects.filter(program=program,employee=respondent).exists() or
                                  MentoringPair.objects.filter(program=program).filter(Q(mentor=respondent)|Q(mentee=respondent)).exists()):
            raise ValidationError({'respondent':'Сотрудник не участвует в выбранной программе'})
        if template.target_role == 'mentor' and not (has_role(respondent.user, 'mentor') or MentoringPair.objects.filter(mentor=respondent).exists() or ProgramParticipant.objects.filter(employee=respondent,role='mentor').exists()):
            raise ValidationError({'respondent':'Анкета предназначена наставнику'})
        if template.target_role == 'mentee' and not (MentoringPair.objects.filter(mentee=respondent).exists() or ProgramParticipant.objects.filter(employee=respondent,role='mentee').exists()):
            raise ValidationError({'respondent':'Анкета предназначена наставляемому'})
        phase = values['phase']
        if phase == 'followup' and not SurveyResponse.objects.filter(
            template=template,respondent=respondent,program=program,pair=pair,phase='baseline',
        ).exists():
            raise ValidationError({'phase':'Сначала должна быть выполнена первичная диагностика'})
        # Serialize competing assignments on the respondent row (including NULL context).
        Employee.objects.select_for_update().get(pk=respondent.pk)
        if SurveyAssignment.objects.filter(template=template,respondent=respondent,program=program,pair=pair,phase=phase,status='pending').exists():
            raise ValidationError({'respondent':'Такое назначение уже ожидает заполнения'})
        mentor_only = not staff(user)
        assignment = serializer.save(assigned_by=actor, mentor_only=mentor_only)
        if mentor_only:
            assignment.result_recipients.set([actor])
        else:
            assignment.result_recipients.add(*hr_recipients().values_list('pk', flat=True))
        record_event(user, "survey_assigned", "survey_assignment", assignment.pk)
        if assignment.respondent_id != actor.pk:
            notify(assignment.respondent_id, "survey_assigned", assignment.pk, "Назначена анкета", "/surveys")


class AssignmentCancel(APIView):
    permission_classes = (permissions.IsAuthenticated,)
    @transaction.atomic
    def post(self, request, pk):
        assignment = get_object_or_404(SurveyAssignment.objects.select_for_update(),pk=pk)
        if assignment.feedback_task_id and not staff(request.user):
            raise PermissionDenied('Назначением обратной связи управляет HR.')
        actor = actor_employee(request.user)
        if not actor or not (staff(request.user) or assignment.assigned_by_id==actor.pk):
            raise PermissionDenied('Нет доступа к назначению')
        if assignment.status != 'pending': raise ValidationError('Можно отменить только ожидающее назначение')
        assignment.status='cancelled'
        assignment.save(update_fields=['status'])
        record_event(request.user, "survey_cancelled", "survey_assignment", assignment.pk, before="pending", after="cancelled")
        if assignment.respondent_id != actor.pk:
            notify(assignment.respondent_id, "survey_cancelled", assignment.pk, "Назначение анкеты отменено", "/surveys")
        return Response(AssignmentSerializer(assignment).data)


class AccessGrantList(generics.ListCreateAPIView):
    permission_classes=(HasAnyRole,)
    allowed_roles=("admin",)
    serializer_class=AccessGrantSerializer

    def get_queryset(self):
        return SurveyAccessGrant.objects.all()

    @transaction.atomic
    def perform_create(self, serializer):
        actor=actor_employee(self.request.user)
        if actor is None: raise PermissionDenied('Нужен профиль сотрудника')
        values=serializer.validated_data
        respondent,grantee=values['respondent'],values['grantee']
        pair,program=values.get('pair'),values.get('program')
        if respondent.pk == grantee.pk: raise ValidationError('Собственные ответы доступны без разрешения')
        if pair:
            if program is None or pair.program_id != program.pk or respondent.pk not in (pair.mentor_id,pair.mentee_id):
                raise ValidationError({'pair':'Неверный контекст пары'})
        if values.get('expires_at') and values['expires_at']<=timezone.now():
            raise ValidationError({'expires_at':'Дата окончания должна быть в будущем'})
        grant = serializer.save(granted_by=actor)
        record_event(self.request.user, "survey_access_granted", "survey_access_grant", grant.pk)


class AccessGrantRevoke(APIView):
    permission_classes=(HasAnyRole,)
    allowed_roles=("admin",)
    @transaction.atomic
    def post(self,request,pk):
        grant=get_object_or_404(SurveyAccessGrant.objects.select_for_update(),pk=pk)
        if grant.revoked_at is None:
            grant.revoked_at=timezone.now()
            grant.save(update_fields=['revoked_at'])
            record_event(request.user, "survey_access_revoked", "survey_access_grant", grant.pk)
        return Response(AccessGrantSerializer(grant).data)
