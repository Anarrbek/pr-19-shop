from rest_framework import serializers
from .models import Direction, Course, Group, Question, Choice, Exam


class DirectionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Direction
        fields = ('id', 'name')


class CourseSerializer(serializers.ModelSerializer):
    direction = DirectionSerializer(read_only=True)
    direction_id = serializers.PrimaryKeyRelatedField(queryset=Direction.objects.all(), source='direction', write_only=True)

    class Meta:
        model = Course
        fields = ('id', 'title', 'direction', 'direction_id')


class GroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = Group
        fields = ('id', 'name', 'course', 'teacher')


class ChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Choice
        fields = ('id', 'text', 'is_correct')


class QuestionSerializer(serializers.ModelSerializer):
    choices = ChoiceSerializer(many=True)

    class Meta:
        model = Question
        fields = ('id', 'course', 'text', 'choices')

    def create(self, validated_data):
        choices_data = validated_data.pop('choices', [])
        question = Question.objects.create(**validated_data)
        for ch in choices_data:
            Choice.objects.create(question=question, **ch)
        return question

    def update(self, instance, validated_data):
        choices_data = validated_data.pop('choices', None)
        instance.text = validated_data.get('text', instance.text)
        instance.save()
        if choices_data is not None:
            instance.choices.all().delete()
            for ch in choices_data:
                Choice.objects.create(question=instance, **ch)
        return instance


class ExamSerializer(serializers.ModelSerializer):
    class Meta:
        model = Exam
        fields = ('id', 'course', 'group', 'title', 'questions_count', 'duration_minutes', 'opens_at', 'closes_at', 'is_active')
