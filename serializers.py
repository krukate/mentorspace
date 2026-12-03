from rest_framework import serializers
from django.utils import timezone
from .models import MentoringProgram, ProgramStage, MentorProfile, MentorCompetency, ProgramParticipant, MentoringPair, PairStage, MentoringSession, MentoringTask, TaskSubmission, TaskReview

class ProgramSerializer(serializers.ModelSerializer):
    code = serializers.RegexField(r"^[A-Za-z0-9_-]+$", max_length=40, required=False)

    def validate_publish_pairs_at(self, value):
        if self.instance and self.instance.publish_pairs_at and self.instance.publish_pairs_at <= timezone.now():
            raise serializers.ValidationError("Назначения уже опубликованы.")
        if value is None and self.instance and self.instance.pairs.filter(status="planned").exists():
            raise serializers.ValidationError("Для подготовленных пар требуется срок публикации.")
        if value and value <= timezone.now():
            raise serializers.ValidationError("Выберите будущие дату и время публикации.")
        return value

    def validate_code(self, value):
        code = value.upper()
        programs = MentoringProgram.objects.filter(code=code)
        if self.instance is not None:
            programs = programs.exclude(pk=self.instance.pk)
        if programs.exists():
            raise serializers.ValidationError("Этот код программы уже используется.")
        return code

    class Meta:
        model = MentoringProgram
        fields = '__all__'
        read_only_fields = ('responsible','finished_at')
    def validate(self, attrs):
        if self.instance is None and attrs.get('status','draft') != 'draft':
            raise serializers.ValidationError({'status':'Новая программа создаётся как черновик'})
        start = attrs.get('start_date', getattr(self.instance,'start_date',None))
        end = attrs.get('end_date', getattr(self.instance,'end_date',None))
        if start and end and end < start:
            raise serializers.ValidationError('Конец программы раньше начала')
        if 'status' in attrs and self.instance and attrs['status'] != self.instance.status:
            raise serializers.ValidationError({'status':'Используйте действия запуска или завершения программы'})
        if self.instance and self.instance.status in ('completed','cancelled'):
            raise serializers.ValidationError('Завершённую программу нельзя редактировать')
        return attrs

class StageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProgramStage
        fields = ('id','program','stage_order','title','description','is_required')
        read_only_fields = ('program',)
    def validate_stage_order(self, value):
        if value < 1: raise serializers.ValidationError('Порядок этапа начинается с 1')
        return value

class ParticipantSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source='employee.full_name', read_only=True)
    class Meta:
        model = ProgramParticipant
        fields = ('id','program','employee','employee_name','role','status','request_text','consent_recorded_at','consent_reference')
        read_only_fields = ('program',)

    def validate(self, attrs):
        if attrs.get('status','active') not in ('active','completed'):
            raise serializers.ValidationError({'status':'Недопустимый статус участия'})
        return attrs

class MentorCompetencySerializer(serializers.ModelSerializer):
    class Meta:
        model = MentorCompetency
        fields = ('competency','proficiency_level')

class ProfileSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source='employee.full_name',read_only=True)
    competencies = MentorCompetencySerializer(many=True, read_only=True)
    active_pairs = serializers.SerializerMethodField()
    class Meta:
        model = MentorProfile
        fields = ('id','employee','employee_name','specialization','experience','capacity','is_available','competencies','active_pairs')
        read_only_fields = ('employee','active_pairs')
    def validate_capacity(self,value):
        if self.instance and value < self.instance.employee.mentor_pairs.filter(status__in=('active', 'planned')).count():
            raise serializers.ValidationError('Ёмкость меньше текущей нагрузки')
        return value
    def get_active_pairs(self,obj):
        return obj.employee.mentor_pairs.filter(status__in=('active', 'planned')).count()

class PairSerializer(serializers.ModelSerializer):
    mentee_manager = serializers.IntegerField(source='mentee.manager_id', read_only=True)
    plan_id = serializers.SerializerMethodField()

    def get_plan_id(self, pair):
        plan = getattr(pair, "development_plan", None)
        if plan is None:
            return None
        request = self.context.get("request")
        if plan.status == "draft" and request and request.user.pk != pair.mentor.user_id:
            from apps.accounts.permissions import has_role
            if not has_role(request.user, "hr", "admin"):
                return None
        if request and plan.status in ('revision', 'pending_approval'):
            from apps.idp.views import visible_plans
            if not visible_plans(request.user).filter(pk=plan.pk).exists():
                return None
        return plan.pk
    mentor_name = serializers.CharField(source='mentor.full_name',read_only=True)
    mentee_name = serializers.CharField(source='mentee.full_name',read_only=True)
    program_title = serializers.CharField(source='program.title',read_only=True)
    class Meta:
        model = MentoringPair
        fields = '__all__'
        read_only_fields = ('program','mentor','mentee','assigned_by','status','started_at','ended_at','end_reason')

class PairStageSerializer(serializers.ModelSerializer):
    stage_title = serializers.CharField(source="stage.title", read_only=True)

    class Meta:
        model = PairStage
        fields = '__all__'

class SessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = MentoringSession
        fields = '__all__'
        read_only_fields = ('pair','status','actual_at','outcome_summary')

    def validate_planned_at(self, value):
        if value < timezone.now():
            raise serializers.ValidationError('Дата встречи должна быть в будущем')
        return value

class TaskSerializer(serializers.ModelSerializer):
    plan_id = serializers.SerializerMethodField()

    def get_plan_id(self, task):
        if task.goal_id:
            return task.goal.plan_id
        return task.activity.goal.plan_id if task.activity_id else None

    class Meta:
        model = MentoringTask
        fields = '__all__'
        read_only_fields = ('pair','status')

    def validate(self, attrs):
        goal = attrs.get('goal',getattr(self.instance,'goal',None))
        activity = attrs.get('activity',getattr(self.instance,'activity',None))
        if goal and activity:
            raise serializers.ValidationError('Укажите только цель ИПР или мероприятие, но не оба одновременно')
        return attrs

    def validate_due_at(self, value):
        if self.instance is None and value is not None and value < timezone.now():
            raise serializers.ValidationError('Срок задания не может быть в прошлом')
        return value

class SubmissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = TaskSubmission
        fields = '__all__'

class ReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = TaskReview
        fields = '__all__'
