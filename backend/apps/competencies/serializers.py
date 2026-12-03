from rest_framework import serializers
from .models import Competency, PositionCompetency, AssessmentSession, AssessmentScore

class CompetencySerializer(serializers.ModelSerializer):
    class Meta:
        model = Competency
        fields = ('id', 'code', 'name', 'type', 'description')

class RequirementSerializer(serializers.ModelSerializer):
    class Meta:
        model = PositionCompetency
        fields = ('id', 'position', 'competency', 'required_level')

class ScoreSerializer(serializers.ModelSerializer):
    class Meta:
        model = AssessmentScore
        fields = ('competency', 'level', 'comment')

class AssessmentSerializer(serializers.ModelSerializer):
    scores = ScoreSerializer(many=True)
    evaluator = serializers.PrimaryKeyRelatedField(read_only=True)
    assessed_at = serializers.DateTimeField(read_only=True)

    class Meta:
        model = AssessmentSession
        fields = ('id', 'employee', 'evaluator', 'assessment_type', 'phase', 'assessed_at', 'scores')
        read_only_fields = ('id',)

    def validate_scores(self, value):
        if not value:
            raise serializers.ValidationError('Укажите хотя бы одну компетенцию')
        ids = [item['competency'].pk for item in value]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError('Повторная компетенция в одной оценке')
        return value

    def create(self, validated_data):
        from django.db import transaction
        scores = validated_data.pop('scores')
        with transaction.atomic():
            session = AssessmentSession.objects.create(**validated_data)
            AssessmentScore.objects.bulk_create([AssessmentScore(assessment=session, **item) for item in scores])
        return session
