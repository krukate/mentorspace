from apps.audit.services import record_event
from django.db.models import Q
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, serializers, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.accounts.models import Employee
from apps.accounts.permissions import has_role
from . import services
from .events import record_mentoring_event
from .models import MentoringProgram, ProgramStage, ProgramParticipant, MentorProfile, MentorCompetency, MentoringPair, MentoringSession, MentoringTask, TaskSubmission, PairStage
from .serializers import ProgramSerializer, StageSerializer, ParticipantSerializer, ProfileSerializer, PairSerializer, PairStageSerializer, SessionSerializer, TaskSerializer, SubmissionSerializer, ReviewSerializer

def staff(user):
    return has_role(user, 'hr','admin')

def visible_pairs(user):
    qs = MentoringPair.objects.select_related('program','mentor','mentee__manager','development_plan')
    if staff(user): return qs
    predicate = Q(mentor__user=user) | Q(mentee__user=user)
    if has_role(user,'manager'):
        predicate |= Q(mentee__manager__user=user)
    return qs.exclude(status="planned").filter(predicate)

def visible_programs(user):
    if staff(user): return MentoringProgram.objects.all()
    predicate = Q(participants__employee__user=user) | Q(pairs__in=visible_pairs(user))
    if has_role(user,'manager'):
        predicate |= Q(participants__employee__manager__user=user)
    return MentoringProgram.objects.filter(predicate).distinct()

def get_pair(request, pk):
    return get_object_or_404(visible_pairs(request.user),pk=pk)

class StaffWrite(permissions.BasePermission):
    def has_permission(self,request,view):
        return request.method in permissions.SAFE_METHODS or staff(request.user)

def save_program(serializer, **fields):
    try:
        with transaction.atomic():
            return serializer.save(**fields)
    except IntegrityError as error:
        if getattr(getattr(error.__cause__, "diag", None), "constraint_name", None) == "mentoring_programs_code_key":
            raise ValidationError({"code": "Этот код программы уже используется."}) from error
        raise


class ProgramList(generics.ListCreateAPIView):
    serializer_class = ProgramSerializer
    permission_classes = [permissions.IsAuthenticated,StaffWrite]
    def get_queryset(self):
        qs = visible_programs(self.request.user).order_by('-start_date','-pk')
        if self.request.query_params.get('status'): qs = qs.filter(status=self.request.query_params['status'])
        if self.request.query_params.get('search'): qs = qs.filter(Q(title__icontains=self.request.query_params['search']) | Q(code__icontains=self.request.query_params['search']))
        return qs
    @transaction.atomic
    def perform_create(self,serializer):
        if not getattr(self.request.user,'employee',None): raise ValidationError('Нет профиля сотрудника')
        program = save_program(serializer, responsible=self.request.user.employee)
        record_event(self.request.user, "program_created", "program", program.pk)

class ProgramDetail(generics.RetrieveUpdateAPIView):
    serializer_class = ProgramSerializer
    permission_classes = [permissions.IsAuthenticated,StaffWrite]
    http_method_names = ('get','patch','head','options')
    def get_queryset(self): return visible_programs(self.request.user)
    @transaction.atomic
    def perform_update(self,serializer):
        program = MentoringProgram.objects.select_for_update().get(pk=serializer.instance.pk)
        if program.status in ('completed','cancelled'):
            raise ValidationError('Завершённая программа недоступна для редактирования')
        serializer.instance=program
        if "publish_pairs_at" in serializer.validated_data:
            serializer.validate_publish_pairs_at(serializer.validated_data["publish_pairs_at"])
        if any(getattr(program, field) != value for field, value in serializer.validated_data.items()):
            save_program(serializer)
            record_event(self.request.user, "program_updated", "program", program.pk)

class StageList(generics.ListCreateAPIView):
    serializer_class = StageSerializer
    permission_classes = [permissions.IsAuthenticated,StaffWrite]
    def get_queryset(self):
        return ProgramStage.objects.filter(program=get_object_or_404(visible_programs(self.request.user),pk=self.kwargs['program_id']))
    @transaction.atomic
    def perform_create(self, serializer):
        program=get_object_or_404(visible_programs(self.request.user).select_for_update(),pk=self.kwargs['program_id'])
        if program.status != 'draft': raise ValidationError('Редактировать этапы можно только в черновике')
        stage = serializer.save(program=program)
        record_event(self.request.user, "stage_created", "program_stage", stage.pk)

class ParticipantList(generics.ListCreateAPIView):
    serializer_class = ParticipantSerializer
    permission_classes = [permissions.IsAuthenticated,StaffWrite]
    def get_queryset(self):
        return ProgramParticipant.objects.filter(program=get_object_or_404(visible_programs(self.request.user),pk=self.kwargs['program_id']))
    @transaction.atomic
    def perform_create(self, serializer):
        program=get_object_or_404(visible_programs(self.request.user).select_for_update(),pk=self.kwargs['program_id'])
        if program.status not in ('draft','active'): raise ValidationError('Регистрация в завершённую программу запрещена')
        participant = serializer.save(program=program)
        record_event(self.request.user, "participant_created", "program_participant", participant.pk)

class MyProfile(APIView):
    def get(self,request):
        return Response(ProfileSerializer(get_object_or_404(MentorProfile, employee__user=request.user)).data)
    def put(self,request): return self.save(request)
    def patch(self,request): return self.save(request,partial=True)
    @transaction.atomic
    def save(self,request,partial=False):
        if not has_role(request.user,'mentor','hr','admin'):
            raise PermissionDenied('Требуется роль наставника')
        employee = getattr(request.user,'employee',None)
        if employee is None: raise ValidationError('Нет профиля сотрудника')
        profile,created = MentorProfile.objects.get_or_create(employee=employee)
        profile = MentorProfile.objects.select_for_update().get(pk=profile.pk)
        serializer = ProfileSerializer(profile,data=request.data,partial=partial)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        record_event(request.user, "mentor_profile_created" if created else "mentor_profile_updated", "mentor_profile", profile.pk)
        return Response(serializer.data)

class AssignmentPrograms(APIView):
    def get(self, request):
        if not has_role(request.user, "hr", "admin", "manager"):
            raise PermissionDenied()
        from django.utils import timezone
        open_schedule = Q(publish_pairs_at__gt=timezone.now()) | Q(publish_pairs_at__isnull=True)
        programs = MentoringProgram.objects.filter(open_schedule, status__in=("draft", "active")).order_by("title", "pk")
        if not staff(request.user):
            programs = programs.filter(status="active", publish_pairs_at__isnull=True)
        return Response(list(programs.values("id", "title", "code", "status", "publish_pairs_at")))


def editable_draft(request, program):
    value = request.query_params.get("draft")
    if not value:
        return None
    if not staff(request.user) or not value.isdecimal():
        raise ValidationError("Некорректный черновик.")
    return get_object_or_404(MentoringPair, pk=value, program=program, status="planned").pk


class AssignmentMentees(APIView):
    def get(self, request, program_id):
        if not has_role(request.user, "hr", "admin", "manager"):
            raise PermissionDenied()
        program = get_object_or_404(MentoringProgram, pk=program_id)
        if program.status not in ("draft", "active"):
            raise ValidationError("Выберите активную программу.")
        draft_id = editable_draft(request, program)
        employees = Employee.objects.filter(user__is_active=True).exclude(
            pk__in=MentoringPair.objects.filter(program=program, status__in=("active","planned")).exclude(pk=draft_id).values("mentee_id"),
        ).exclude(
            pk__in=ProgramParticipant.objects.filter(program=program, role="mentee")
            .exclude(status="active").values("employee_id"),
        )
        if not staff(request.user):
            employees = employees.filter(manager__user=request.user)
        return Response(list(employees.order_by("full_name", "pk").values("id", "full_name")))


class PairParticipantSelection(serializers.Serializer):
    program_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1)
    mentee_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1)


class CandidateRequest(PairParticipantSelection):
    competency_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1, required=False)
    specialization = serializers.CharField(max_length=200, required=False)


class Candidates(APIView):
    def get(self,request):
        query = CandidateRequest(data=request.query_params)
        query.is_valid(raise_exception=True)
        data = query.validated_data
        mentee = get_object_or_404(Employee, pk=data["mentee_id"])
        if not services.can_manage(request.user,mentee): raise PermissionDenied()
        program = get_object_or_404(MentoringProgram, pk=data["program_id"])
        if program.status not in ("draft","active") or not mentee.user.is_active:
            raise ValidationError("Выберите активную программу и действующего сотрудника.")
        profiles = MentorProfile.objects.filter(
            is_available=True, capacity__gt=0, employee__user__is_active=True,
        ).exclude(employee=mentee).exclude(
            employee_id__in=ProgramParticipant.objects.filter(program=program, role="mentor")
            .exclude(status="active").values("employee_id"),
        ).select_related("employee").distinct()
        if specialization := data.get("specialization"):
            profiles = profiles.filter(specialization__icontains=specialization)
        if competency_id := data.get("competency_id"):
            profiles = profiles.filter(competencies__competency_id=competency_id)
        draft_id = editable_draft(request, program)
        available = (p for p in profiles.order_by("employee__full_name", "id")
                     if p.employee.mentor_pairs.filter(status__in=("active","planned")).exclude(pk=draft_id).count() < p.capacity)
        return Response(ProfileSerializer(available, many=True).data)

class PairList(generics.ListAPIView):
    serializer_class = PairSerializer
    def get_queryset(self):
        qs=visible_pairs(self.request.user).order_by('-started_at','-pk')
        if self.request.query_params.get('status'): qs=qs.filter(status=self.request.query_params['status'])
        if self.request.query_params.get('program_id'): qs=qs.filter(program_id=self.request.query_params['program_id'])
        return qs

class PairDetail(generics.RetrieveAPIView):
    serializer_class = PairSerializer
    def get_queryset(self): return visible_pairs(self.request.user)

class PairPlanDates(serializers.Serializer):
    period_start = serializers.DateField()
    period_end = serializers.DateField()

    def validate(self, attrs):
        if attrs["period_end"] < attrs["period_start"]:
            raise ValidationError("Окончание ИПР раньше начала.")
        return attrs


def create_pair_plan(pair, actor, dates):
    from apps.idp.models import DevelopmentPlan, PlanStatusEvent
    plan = DevelopmentPlan.objects.create(pair=pair, employee=pair.mentee, **dates)
    PlanStatusEvent.objects.create(plan=plan, actor=actor.employee, to_status='draft')
    record_event(actor, "idp_created", "idp_plan", plan.pk, after="draft")
    return plan


class PairPlan(APIView):
    @transaction.atomic
    def post(self, request, pk):
        pair = get_object_or_404(visible_pairs(request.user).select_for_update(of=("self",)), pk=pk)
        if pair.mentor.user_id != request.user.pk or pair.status != 'active':
            raise PermissionDenied("ИПР создаёт наставник опубликованной пары.")
        from apps.idp.models import DevelopmentPlan
        if DevelopmentPlan.objects.filter(pair=pair).exists():
            raise services.Conflict("У пары уже есть ИПР.")
        dates = PairPlanDates(data=request.data)
        dates.is_valid(raise_exception=True)
        plan = create_pair_plan(pair, request.user, dates.validated_data)
        return Response({"id": plan.pk}, status=201)


class PairAssignmentRequest(PairParticipantSelection):
    publish_at = serializers.DateTimeField(required=False)
    draft_id = serializers.IntegerField(min_value=1, required=False)
    plan = PairPlanDates(required=False)
    mentor_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1)


class MentorReplacementRequest(serializers.Serializer):
    mentor_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1)
    reason = serializers.CharField(max_length=4000)


class Assign(APIView):
    @transaction.atomic
    def post(self,request):
        form = PairAssignmentRequest(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        program = get_object_or_404(MentoringProgram, pk=data["program_id"])
        mentor = get_object_or_404(Employee, pk=data["mentor_id"])
        mentee = get_object_or_404(Employee.objects.select_related("manager"), pk=data["mentee_id"])
        if data.get("plan") and not staff(request.user):
            raise PermissionDenied()
        if data.get("draft_id"):
            get_object_or_404(MentoringPair, pk=data["draft_id"], program=program, status="planned")
        pair = services.assign_pair(program, mentor, mentee, request.user,
                                    draft_id=data.get("draft_id"), publish_at=data.get("publish_at"))
        if dates := data.get("plan"):
            if hasattr(pair, "development_plan"):
                plan = pair.development_plan
                plan.period_start, plan.period_end = dates["period_start"], dates["period_end"]
                plan.save(update_fields=["period_start", "period_end"])
            else:
                create_pair_plan(pair, request.user, dates)
        return Response(PairSerializer(pair).data,status=status.HTTP_201_CREATED)

class PairAction(APIView):
    def post(self,request,pk,action):
        pair = get_pair(request,pk)
        if action == 'complete':
            result = services.end_pair(pair.pk,request.user,request.data.get('reason',''))
        elif action == 'replace-mentor':
            form = MentorReplacementRequest(data=request.data)
            form.is_valid(raise_exception=True)
            mentor = get_object_or_404(Employee, pk=form.validated_data["mentor_id"])
            result = services.replace_pair(pair.pk, mentor, request.user, form.validated_data["reason"])
        else: raise ValidationError('Неизвестная операция')
        return Response(PairSerializer(result).data)

class PairSessions(generics.ListCreateAPIView):
    serializer_class = SessionSerializer
    def get_queryset(self): return MentoringSession.objects.filter(pair=get_pair(self.request,self.kwargs['pair_id']))
    @transaction.atomic
    def perform_create(self,serializer):
        pair = get_pair(self.request,self.kwargs['pair_id'])
        if pair.status != 'active' or pair.mentor.user_id != self.request.user.pk: raise PermissionDenied()
        session=serializer.save(pair=pair)
        record_mentoring_event(actor=self.request.user.employee,program=pair.program,pair=pair,event_type='session_scheduled',details={'session_id':session.pk})

class SessionAction(APIView):
    @transaction.atomic
    def post(self,request,pk,action):
        from django.utils import timezone
        session = get_object_or_404(MentoringSession.objects.select_for_update().select_related('pair__mentor'),pair__in=visible_pairs(request.user),pk=pk)
        if session.pair.mentor.user_id != request.user.pk or session.status != 'scheduled' or session.pair.status != 'active': raise PermissionDenied()
        if action == 'hold':
            if not isinstance(request.data.get('outcome_summary'),str) or not request.data['outcome_summary'].strip(): raise ValidationError({'outcome_summary':'Укажите результат встречи'})
            session.status = 'held';session.actual_at = timezone.now();session.outcome_summary = request.data['outcome_summary']
        elif action == 'cancel':
            session.status = 'cancelled'
        else: raise ValidationError('Неизвестная операция')
        session.save()
        record_mentoring_event(actor=request.user.employee,program=session.pair.program,pair=session.pair,event_type='session_'+action,details={'session_id':session.pk})
        return Response(SessionSerializer(session).data)

class PairTasks(generics.ListCreateAPIView):
    serializer_class = TaskSerializer
    def get_queryset(self):
        return MentoringTask.objects.filter(pair=get_pair(self.request,self.kwargs['pair_id'])).select_related(
            'goal', 'activity__goal',
        ).order_by('pk')
    @transaction.atomic
    def perform_create(self,serializer):
        pair = get_pair(self.request,self.kwargs['pair_id'])
        if pair.mentor.user_id != self.request.user.pk or pair.status != 'active': raise PermissionDenied()
        goal = serializer.validated_data.get('goal'); activity = serializer.validated_data.get('activity')
        if goal and activity: raise ValidationError('Связь допустима с одной целью или мероприятием ИПР')
        if goal or activity:
            goals, activities = services.pair_task_link_options(pair)
            if goal and not goals.filter(pk=goal.pk).exists():
                raise ValidationError({"goal": "Цель недоступна для задания этой пары."})
            if activity and not activities.filter(pk=activity.pk).exists():
                raise ValidationError({"activity": "Мероприятие недоступно для задания этой пары."})
        task=serializer.save(pair=pair)
        record_mentoring_event(actor=self.request.user.employee,program=pair.program,pair=pair,event_type='task_assigned',details={'task_id':task.pk})

class TaskDetail(generics.RetrieveDestroyAPIView):
    @transaction.atomic
    def perform_destroy(self, instance):
        task = get_object_or_404(MentoringTask.objects.select_for_update(of=('self',)).select_related(
            'pair__mentor', 'pair__mentee__manager'), pk=instance.pk)
        user = self.request.user
        manager = task.pair.mentee.manager
        if not (task.pair.mentor.user_id == user.pk or
                (manager and manager.user_id == user.pk and has_role(user, 'manager'))):
            raise PermissionDenied('Удалить задачу может наставник пары или руководитель наставляемого.')
        task.status = 'deleted'
        task.save(update_fields=['status'])
        task.feedback_assignments.filter(status='pending').update(status='cancelled')
        record_event(user, 'task_deleted', 'mentoring_task', task.pk)

    serializer_class = TaskSerializer
    def get_queryset(self): return MentoringTask.objects.filter(pair__in=visible_pairs(self.request.user))

class TaskSubmit(APIView):
    def post(self,request,pk):
        task = get_object_or_404(MentoringTask.objects.select_related('pair__mentee'),pair__in=visible_pairs(request.user),pk=pk)
        submission = services.submit_task(task,request.user,request.data.get('result_text',''))
        return Response(SubmissionSerializer(submission).data,status=201)

class SubmissionReview(APIView):
    def post(self,request,pk):
        submission = get_object_or_404(TaskSubmission.objects.select_related('task__pair__mentor'),task__in=MentoringTask.objects.filter(pair__in=visible_pairs(request.user)),pk=pk)
        accepted = request.data.get('accepted')
        if type(accepted) is not bool: raise ValidationError({'accepted':'Укажите true или false'})
        review = services.review_submission(submission,request.user,accepted,request.data.get('comment',''))
        return Response(ReviewSerializer(review).data,status=201)

class TaskHistory(APIView):
    def get(self,request,pk):
        task = get_object_or_404(MentoringTask.objects.filter(pair__in=visible_pairs(request.user)),pk=pk)
        submissions = task.submissions.select_related('review').order_by('attempt_no')
        return Response([{'submission':SubmissionSerializer(s).data, 'review':ReviewSerializer(s.review).data if hasattr(s,'review') else None} for s in submissions])


class ProgramAction(APIView):
    def post(self,request,pk,action):
        program=get_object_or_404(visible_programs(request.user),pk=pk)
        return Response(ProgramSerializer(services.change_program(program.pk,request.user,action)).data)

class StageDetail(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = StageSerializer
    permission_classes = [permissions.IsAuthenticated,StaffWrite]
    http_method_names = ('get','patch','delete','head','options')
    def get_queryset(self): return ProgramStage.objects.filter(program__in=visible_programs(self.request.user))
    @transaction.atomic
    def perform_update(self,serializer):
        if serializer.instance.program.status!='draft': raise ValidationError('Изменять этапы можно только в черновике')
        stage = serializer.save()
        record_event(self.request.user, "stage_updated", "program_stage", stage.pk)
    @transaction.atomic
    def perform_destroy(self,instance):
        if instance.program.status!='draft': raise ValidationError('Удалять этапы можно только в черновике')
        record_event(self.request.user, "stage_deleted", "program_stage", instance.pk)
        instance.delete()

class ParticipantDetail(generics.RetrieveUpdateAPIView):
    serializer_class = ParticipantSerializer
    permission_classes = [permissions.IsAuthenticated,StaffWrite]
    http_method_names = ('get','patch','head','options')
    def get_queryset(self): return ProgramParticipant.objects.filter(program__in=visible_programs(self.request.user))
    @transaction.atomic
    def perform_update(self,serializer):
        program = MentoringProgram.objects.select_for_update().get(pk=serializer.instance.program_id)
        member = serializer.instance = ProgramParticipant.objects.select_for_update().get(pk=serializer.instance.pk)
        before = member.status
        target = serializer.validated_data.get("status", before)
        if before == "completed" and target != before:
            raise ValidationError("Завершённое участие нельзя возобновить.")
        if target == "completed" and before != target:
            role = "mentor_id" if member.role == "mentor" else "mentee_id"
            if program.pairs.filter(status__in=("planned", "active"), **{role: member.employee_id}).exists():
                raise ValidationError("Сначала завершите активную пару или измените состав запланированной.")
        if serializer.instance.program.status not in ('draft','active'): raise ValidationError('Программа завершена')
        if any(field in serializer.validated_data for field in ('employee','role','program')): raise ValidationError('Нельзя менять личность и роль участника')
        serializer.save()
        if before != target:
            record_event(self.request.user, "participant_status_changed", "program_participant", member.pk, before=before, after=target)
        elif set(serializer.validated_data) - {"status"}:
            record_event(self.request.user, "participant_updated", "program_participant", member.pk)

class Profiles(generics.ListAPIView):
    serializer_class = ProfileSerializer
    def get_queryset(self):
        qs=MentorProfile.objects.select_related('employee').order_by('employee__full_name')
        if staff(self.request.user): return qs
        return qs.filter(Q(employee__user=self.request.user) | Q(employee__mentor_pairs__in=visible_pairs(self.request.user))).distinct()

class ProfileCompetencies(APIView):
    @transaction.atomic
    def post(self,request):
        from .serializers import MentorCompetencySerializer
        profile=get_object_or_404(MentorProfile,employee__user=request.user)
        data=MentorCompetencySerializer(data=request.data)
        data.is_valid(raise_exception=True)
        if not has_role(request.user,'mentor','admin'): raise PermissionDenied()
        obj,created=MentorCompetency.objects.update_or_create(mentor_profile=profile,competency=data.validated_data['competency'], defaults={'proficiency_level':data.validated_data['proficiency_level']})
        record_event(request.user, "mentor_competency_created" if created else "mentor_competency_updated", "mentor_competency", obj.pk)
        return Response(MentorCompetencySerializer(obj).data,status=201)

class SessionDetail(generics.RetrieveUpdateAPIView):
    serializer_class=SessionSerializer
    http_method_names=('get','patch','head','options')
    def get_queryset(self): return MentoringSession.objects.filter(pair__in=visible_pairs(self.request.user))
    @transaction.atomic
    def perform_update(self,serializer):
        session=MentoringSession.objects.select_for_update().select_related('pair__mentor').get(pk=serializer.instance.pk)
        serializer.instance=session
        if session.status != 'scheduled' or session.pair.status!='active' or session.pair.mentor.user_id!=self.request.user.pk:
            raise PermissionDenied('Изменять можно только запланированную встречу своей активной пары')
        if not any(getattr(session, field) != value for field, value in serializer.validated_data.items()):
            return
        before=session.planned_at.isoformat()
        serializer.save()
        record_mentoring_event(actor=self.request.user.employee,program=session.pair.program,pair=session.pair,event_type='session_rescheduled',details={'session_id':session.pk,'previous_date':before})

class PairStageList(generics.ListAPIView):
    serializer_class=PairStageSerializer
    def get_queryset(self):
        pair=get_pair(self.request,self.kwargs['pair_id'])
        return PairStage.objects.filter(pair=pair).select_related('stage').order_by('stage__stage_order')

class PairStageUpdate(APIView):
    def post(self,request,pk):
        stage=get_object_or_404(PairStage.objects.select_related('stage','pair__mentor'),pair__in=visible_pairs(request.user),pk=pk)
        result=services.update_pair_stage(stage.pair,stage,request.user,request.data.get('status'))
        return Response(PairStageSerializer(result).data)

class PairIdp(APIView):
    def get(self,request,pk):
        from apps.idp.models import DevelopmentGoal
        pair=get_pair(request,pk)
        goals=DevelopmentGoal.objects.filter(plan__employee=pair.mentee).exclude(plan__status='draft').select_related('competency')
        tasks=MentoringTask.objects.filter(pair=pair).filter(Q(goal__in=goals)|Q(activity__goal__in=goals))
        linked_goal_ids=set(tasks.values_list('goal_id',flat=True)) | set(tasks.values_list('activity__goal_id',flat=True))
        # Only goals explicitly linked by tasks of this pair, no other private IDP data.
        return Response([{'id':g.pk,'title':g.title,'status':g.status,'competency_id':g.competency_id,'target_level':g.target_level,'deadline':g.deadline,'accepted_tasks':tasks.filter(Q(goal_id=g.pk)|Q(activity__goal_id=g.pk),status='completed').count()} for g in goals if g.pk in linked_goal_ids])

class PairTaskOptions(APIView):
    def get(self, request, pair_id):
        pair = get_pair(request, pair_id)
        if pair.mentor.user_id != request.user.pk or pair.status != "active":
            raise PermissionDenied()
        goals, activities = services.pair_task_link_options(pair)
        return Response({
            "goals": list(goals.order_by("title", "pk").values("id", "title")),
            "activities": list(activities.order_by("title", "pk").values("id", "title", "goal__title")),
        })


class PairSummary(APIView):
    def get(self,request,pk):
        pair=get_pair(request,pk)
        tasks=MentoringTask.objects.filter(pair=pair)
        total=tasks.count(); completed=tasks.filter(status='completed').count()
        now=__import__('django.utils.timezone',fromlist=['now']).now()
        sessions=MentoringSession.objects.filter(pair=pair)
        return Response({'tasks_total':total,'tasks_completed':completed,'tasks_overdue':tasks.filter(due_at__lt=now).exclude(status__in=['completed','cancelled']).count(),'task_progress':round(completed*100/total) if total else 0,'sessions_held':sessions.filter(status='held').count(),'sessions_planned':sessions.filter(status='scheduled').count(),'stages_completed':pair.pair_stages.filter(status='completed').count(),'stages_total':pair.pair_stages.count()})

class PairEvents(generics.ListAPIView):
    def get(self,request,pk):
        pair=get_pair(request,pk)
        return Response([{'type':e.event_type,'details':e.details,'created_at':e.created_at} for e in pair.events.select_related('actor').order_by('-created_at','-pk')[:100]])

class MySessions(generics.ListAPIView):
    serializer_class=SessionSerializer
    def get_queryset(self): return MentoringSession.objects.filter(pair__in=visible_pairs(self.request.user)).order_by('-planned_at')

class MyTasks(generics.ListAPIView):
    serializer_class=TaskSerializer
    def get_queryset(self):
        qs=MentoringTask.objects.filter(pair__in=visible_pairs(self.request.user)).order_by('due_at','pk')
        if self.request.query_params.get('status'): qs=qs.filter(status=self.request.query_params['status'])
        return qs


class ProgramSummary(APIView):
    def get(self,request,pk):
        program=get_object_or_404(visible_programs(request.user),pk=pk)
        pairs=visible_pairs(request.user).filter(program=program)
        # Restrict detailed activity to visible pairs for managers and ordinary members.
        task_qs=MentoringTask.objects.filter(pair__in=pairs)
        session_qs=MentoringSession.objects.filter(pair__in=pairs)
        total=task_qs.count(); done=task_qs.filter(status='completed').count()
        return Response({'visible_pairs':pairs.count(),'active_pairs':pairs.filter(status='active').count(),
                         'tasks_total':total,'tasks_completed':done,'task_progress':round(done*100/total) if total else 0,
                         'sessions_held':session_qs.filter(status='held').count()})

class ProgramEvents(APIView):
    def get(self,request,pk):
        program=get_object_or_404(visible_programs(request.user),pk=pk)
        # Program-wide audit is for HR; other viewers receive aggregate results only.
        if not staff(request.user): raise PermissionDenied('История кадровых действий доступна только HR')
        events=program.events.order_by('-created_at','-pk')[:100]
        return Response([{'type':event.event_type,'details':event.details,'created_at':event.created_at}
                         for event in events])

class TaskCancel(APIView):
    def post(self,request,pk):
        task=get_object_or_404(MentoringTask.objects.filter(pair__in=visible_pairs(request.user)),pk=pk)
        return Response(TaskSerializer(services.cancel_task(task.pk,request.user,request.data.get('reason',''))).data)


class TaskDeadline(APIView):
    @transaction.atomic
    def patch(self, request, pk):
        task = get_object_or_404(
            MentoringTask.objects.select_for_update(of=("self",)).select_related("pair__mentor"),
            pk=pk, pair__in=visible_pairs(request.user),
        )
        pair = task.pair
        if pair.mentor.user_id != request.user.pk or pair.status != "active" or task.status not in ("assigned", "revision"):
            raise PermissionDenied("Изменять срок можно для назначенного или возвращённого задания своей активной пары.")
        if set(request.data) != {"due_at"}:
            raise ValidationError({"due_at": "Укажите новый срок или null."})
        serializer = TaskSerializer(task, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        if task.due_at != serializer.validated_data["due_at"]:
            serializer.save()
            record_mentoring_event(
                actor=request.user.employee, program=pair.program, pair=pair,
                event_type="task_due_changed", details={"task_id": task.pk},
            )
        return Response(serializer.data)
