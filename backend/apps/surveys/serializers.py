"""Input constraints and read projections for questionnaires."""
from apps.accounts.models import Employee
from rest_framework import serializers
from .models import SurveyTemplate, SurveyQuestion, SurveyResponse, SurveyAnswer, SurveyAssignment, SurveyAccessGrant


class TemplateSerializer(serializers.ModelSerializer):
    question_count = serializers.IntegerField(read_only=True)
    used = serializers.BooleanField(read_only=True)

    class Meta:
        model = SurveyTemplate
        fields = ('id','title','target_role','purpose','is_active','question_count','used','created_by','feedback_role')
        read_only_fields = ('id','question_count','used','created_by','feedback_role')

    def validate_title(self, value):
        if not value.strip(): raise serializers.ValidationError('Укажите название анкеты')
        return value.strip()


class QuestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = SurveyQuestion
        fields = ('id','position','question_text','answer_type','scale_min','scale_max')
        read_only_fields = ('id',)

    def validate(self, attrs):
        obj = self.instance
        kind = attrs.get('answer_type', obj.answer_type if obj else None)
        lo = attrs.get('scale_min', obj.scale_min if obj else None)
        hi = attrs.get('scale_max', obj.scale_max if obj else None)
        if not attrs.get('question_text', obj.question_text if obj else '').strip():
            raise serializers.ValidationError({'question_text':'Введите текст вопроса'})
        if kind == 'scale':
            if lo is None or hi is None or lo >= hi:
                raise serializers.ValidationError({'scale_max':'Для шкалы задайте минимальное и максимальное значения (максимум больше минимума)'})
            if hi-lo > 20: raise serializers.ValidationError({'scale_max':'Шкала не должна содержать более 21 деления'})
        elif lo is not None or hi is not None:
            raise serializers.ValidationError({'scale_min':'Границы указываются только для шкального вопроса'})
        return attrs


class AnswerReadSerializer(serializers.ModelSerializer):
    question_text = serializers.CharField(source='question.question_text', read_only=True)
    class Meta:
        model = SurveyAnswer
        fields = ('question','question_text','numeric_answer','text_answer')


class ResponseReadSerializer(serializers.ModelSerializer):
    answers = AnswerReadSerializer(many=True, read_only=True)
    respondent_name = serializers.CharField(source="respondent.full_name", read_only=True)
    program_title = serializers.CharField(source="program.title", read_only=True, default=None)
    pair_label = serializers.SerializerMethodField()
    template_title = serializers.CharField(source='template.title', read_only=True)
    feedback_role = serializers.CharField(source='template.feedback_role', read_only=True)

    def get_pair_label(self, response):
        if response.pair_id:
            return f"{response.pair.mentor.full_name} · {response.pair.mentee.full_name}"
        return None

    class Meta:
        model = SurveyResponse
        fields = ('id','template','respondent','program','pair','phase','assignment','submitted_at','answers','respondent_name','program_title','pair_label','template_title','feedback_role')


class AnswerInputSerializer(serializers.Serializer):
    question = serializers.IntegerField(min_value=1)
    numeric_answer = serializers.DecimalField(max_digits=8, decimal_places=2, required=False, allow_null=True)
    text_answer = serializers.CharField(required=False, allow_blank=True, allow_null=True, trim_whitespace=True)


class ResponseInputSerializer(serializers.Serializer):
    assignment = serializers.IntegerField(min_value=1, required=True)
    template = serializers.PrimaryKeyRelatedField(queryset=SurveyTemplate.objects.all())
    program = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    pair = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    phase = serializers.ChoiceField(choices=('baseline','followup'), default='baseline')
    answers = AnswerInputSerializer(many=True, allow_empty=False)

    def validate(self, attrs):
        template = attrs['template']
        if not template.is_active: raise serializers.ValidationError({'template':'Анкета неактивна'})
        questions = {q.id:q for q in template.questions.all()}
        if not questions: raise serializers.ValidationError({'template':'В анкете пока нет вопросов'})
        given = {}
        for a in attrs['answers']:
            pk = a['question']
            if pk in given: raise serializers.ValidationError({'answers':f'Повторный ответ на вопрос {pk}'})
            question = questions.get(pk)
            if not question: raise serializers.ValidationError({'answers':f'Вопрос {pk} не принадлежит выбранной анкете'})
            numeric = a.get('numeric_answer')
            text = a.get('text_answer')
            if question.answer_type == 'text':
                if text is None or not text.strip() or numeric is not None:
                    raise serializers.ValidationError({'answers':f'Вопрос {pk}: требуется непустой текстовый ответ'})
            else:
                if numeric is None or text is not None:
                    raise serializers.ValidationError({'answers':f'Вопрос {pk}: требуется числовой ответ'})
                if question.answer_type == 'scale':
                    if numeric != numeric.to_integral_value() or numeric < question.scale_min or numeric > question.scale_max:
                        raise serializers.ValidationError({'answers':f'Вопрос {pk}: укажите целое число от {question.scale_min} до {question.scale_max}'})
            given[pk] = a
        if set(given) != set(questions):
            raise serializers.ValidationError({'answers':f'Ответьте на все вопросы анкеты: {len(given)} из {len(questions)}'})
        return attrs


class AssignmentSerializer(serializers.ModelSerializer):
    result_recipients = serializers.PrimaryKeyRelatedField(
        many=True, required=False, write_only=True, queryset=Employee.objects.filter(user__is_active=True),
    )
    template_title = serializers.CharField(source='template.title', read_only=True)
    feedback_role = serializers.CharField(source='template.feedback_role', read_only=True)
    assigned_by_name = serializers.CharField(source="assigned_by.full_name", read_only=True)
    program_title = serializers.CharField(source="program.title", read_only=True, default=None)
    class Meta:
        model = SurveyAssignment
        fields = ('id','result_recipients','template','template_title','assigned_by','respondent','program','pair','phase','status','starts_at','due_at','created_at','completed_at','assigned_by_name','program_title','feedback_role')
        read_only_fields = ('id','template_title','assigned_by','status','created_at','completed_at')

    def validate(self, attrs):
        starts_at = attrs.get('starts_at')
        due_at = attrs.get('due_at')
        if starts_at and due_at and due_at <= starts_at:
            raise serializers.ValidationError({
                'due_at': 'Дата окончания должна быть позже даты начала'
            })
        return attrs


class AccessGrantSerializer(serializers.ModelSerializer):
    class Meta:
        model = SurveyAccessGrant
        fields = ('id','grantee','respondent','program','pair','granted_by','can_view_answers','expires_at','revoked_at','created_at')
        read_only_fields = ('id','granted_by','revoked_at','created_at')
