from django.utils import timezone
from rest_framework import serializers
from .models import DevelopmentPlan, DevelopmentGoal, DevelopmentActivity, DevelopmentPlanVersion, PlanDecision, GoalEvaluation, ActivityProgressEvent, PlanStatusEvent

class PlanStatusEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlanStatusEvent
        fields = ('id','actor','from_status','to_status','comment','created_at')
        read_only_fields = fields

class ProgressEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = ActivityProgressEvent
        fields = ('id', 'actor', 'from_status', 'to_status', 'progress', 'comment', 'created_at')
        read_only_fields = fields

class ActivitySerializer(serializers.ModelSerializer):
    overdue = serializers.SerializerMethodField()
    progress_events = ProgressEventSerializer(many=True, read_only=True)
    class Meta:
        model = DevelopmentActivity
        fields = ('id','goal','title','activity_type','due_at','status','result_summary','completed_at','responsible','progress','overdue','progress_events')
        read_only_fields = ('goal','status','completed_at','progress','result_summary','overdue','progress_events')
    def get_overdue(self, obj):
        return bool(obj.due_at and obj.due_at < timezone.localdate() and obj.status != 'completed')
    def validate(self, attrs):
        goal = self.context.get('goal') or (self.instance.goal if self.instance else None)
        if goal:
            responsible = attrs.get('responsible', self.instance.responsible if self.instance else None)
            if responsible and responsible_id_not_allowed(goal.plan.employee_id, responsible.id):
                raise serializers.ValidationError({'responsible': 'Ответственным может быть только владелец ИПР'})
            due = attrs.get('due_at', self.instance.due_at if self.instance else None)
            if due and (due < goal.plan.period_start or due > goal.plan.period_end):
                raise serializers.ValidationError({'due_at': 'Срок мероприятия должен входить в период ИПР'})
        return attrs

def responsible_id_not_allowed(owner_id, responsible_id):
    return owner_id != responsible_id

class GoalSerializer(serializers.ModelSerializer):
    activities = ActivitySerializer(many=True, read_only=True)
    class Meta:
        model = DevelopmentGoal
        fields = ('id','plan','competency','title','success_criteria','share_with_mentor','target_level','deadline','status','priority','activities')
        read_only_fields = ('plan','status')
    def validate(self, attrs):
        competency = attrs.get('competency', self.instance.competency if self.instance else None)
        level = attrs.get('target_level', self.instance.target_level if self.instance else None)
        if level is not None and competency is None:
            raise serializers.ValidationError({'competency': 'Для целевого уровня требуется компетенция'})
        plan = self.context.get('plan') or (self.instance.plan if self.instance else None)
        if plan:
            deadline = attrs.get('deadline', self.instance.deadline if self.instance else None)
            if deadline and not plan.period_start <= deadline <= plan.period_end:
                raise serializers.ValidationError({'deadline': 'Срок цели должен входить в период ИПР'})
        return attrs

class PlanSerializer(serializers.ModelSerializer):
    manager = serializers.IntegerField(source='employee.manager_id', read_only=True)
    mentor = serializers.IntegerField(source='pair.mentor_id', read_only=True, default=None)
    pair_status = serializers.CharField(source='pair.status', read_only=True, default=None)
    employee_name = serializers.CharField(source='employee.full_name', read_only=True)
    goals = GoalSerializer(many=True, read_only=True)
    status_events = PlanStatusEventSerializer(many=True, read_only=True)
    progress = serializers.SerializerMethodField()
    goal_count = serializers.SerializerMethodField()
    activity_count = serializers.SerializerMethodField()
    overdue_count = serializers.SerializerMethodField()
    class Meta:
        model = DevelopmentPlan
        fields = ('id','pair','mentor','manager','pair_status','employee','employee_name','period_start','period_end','status','created_at','updated_at','archived_at','goals','status_events','progress','goal_count','activity_count','overdue_count')
        read_only_fields = ('pair','employee','status','created_at','updated_at','archived_at','goals','status_events','progress','goal_count','activity_count','overdue_count')
    def _activities(self, obj):
        if not hasattr(obj, '_progress_cache'):
            obj._progress_cache = [a for g in obj.goals.all() for a in g.activities.all()]
        return obj._progress_cache
    def get_progress(self, obj):
        activities = self._activities(obj)
        return round(sum(a.progress for a in activities)/len(activities)) if activities else 0
    def get_goal_count(self, obj):
        return len(obj.goals.all())
    def get_activity_count(self, obj):
        return len(self._activities(obj))
    def get_overdue_count(self, obj):
        return sum(1 for a in self._activities(obj) if a.due_at and a.due_at < timezone.localdate() and a.status != 'completed')
    def validate(self, data):
        start = data.get('period_start', getattr(self.instance, 'period_start', None))
        end = data.get('period_end', getattr(self.instance, 'period_end', None))
        if start and end and end < start:
            raise serializers.ValidationError({'period_end': 'Окончание раньше начала периода'})
        if self.instance and self.instance.goals.exists() and (start != self.instance.period_start or end != self.instance.period_end):
            for goal in self.instance.goals.prefetch_related('activities'):
                if goal.deadline and not start <= goal.deadline <= end:
                    raise serializers.ValidationError({'period_end': 'Сроки существующих целей выходят за новый период'})
                if any(a.due_at and not start <= a.due_at <= end for a in goal.activities.all()):
                    raise serializers.ValidationError({'period_end': 'Сроки существующих мероприятий выходят за новый период'})
        return data

class VersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = DevelopmentPlanVersion
        fields = ('version_no','snapshot','approved_by','approved_at')

class DecisionSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlanDecision
        fields = ('decision','comment','reviewer','created_at')

class EvaluationSerializer(serializers.ModelSerializer):
    class Meta:
        model = GoalEvaluation
        fields = ('id','goal','evaluator','result','comment','assessed_at')
