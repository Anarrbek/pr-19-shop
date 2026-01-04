import random
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import status
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
from .models import Exam, ExamAttempt, Question, Choice, Student
from .serializers_api import ExamSerializer
from .permissions import IsStudent


class ExamActionsMixin:
    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated])
    def start(self, request, pk=None):
        exam = get_object_or_404(Exam, pk=pk)
        user = request.user
        # check student role
        if not hasattr(user, 'student_profile'):
            return Response({'detail': 'Only students can start exams'}, status=status.HTTP_403_FORBIDDEN)
        student = user.student_profile
        # group match is checked later against exam.groups (support multi-group assignment)
        # previous strict check removed to allow exam.groups to include other groups
        # check exam active and open
        from django.utils import timezone
        now = timezone.now()
        if exam.opens_at and exam.opens_at > now:
            return Response({'detail': 'Exam not yet open'}, status=status.HTTP_400_BAD_REQUEST)
        if exam.closes_at and exam.closes_at < now:
            return Response({'detail': 'Exam already closed'}, status=status.HTTP_400_BAD_REQUEST)
        if not exam.is_active:
            return Response({'detail': 'Exam is not active'}, status=status.HTTP_400_BAD_REQUEST)
        # prevent repeat (only one attempt per student per exam)
        if ExamAttempt.objects.filter(exam=exam, student=student).exists():
            return Response({'detail': 'Attempt already exists'}, status=status.HTTP_400_BAD_REQUEST)
        # check group membership (support exam.groups if set, else fallback to exam.group)
        groups = list(exam.groups.all()) or [exam.group] if exam.group_id else []
        if student.group not in groups:
            return Response({'detail': 'Not allowed: student not in exam groups'}, status=status.HTTP_403_FORBIDDEN)
        # select random questions
        pool = list(Question.objects.filter(course=exam.course).values_list('id', flat=True))
        if len(pool) < exam.questions_count:
            return Response({'detail': 'Not enough questions in pool'}, status=status.HTTP_400_BAD_REQUEST)
        selected = random.sample(pool, exam.questions_count)
        choices_map = {}
        for qid in selected:
            choices = list(Choice.objects.filter(question_id=qid).values_list('id', flat=True))
            random.shuffle(choices)
            choices_map[str(qid)] = choices
        attempt = ExamAttempt.objects.create(exam=exam, student=student, questions_order=selected, choices_order=choices_map)
        # prepare response: questions and shuffled choices (without is_correct)
        data = []
        for qid in selected:
            q = Question.objects.get(pk=qid)
            choice_ids = choices_map[str(qid)]
            choices = list(Choice.objects.filter(id__in=choice_ids).values('id', 'text'))
            # preserve order according to choice_ids
            id_to_choice = {c['id']: c for c in choices}
            choices_ordered = [id_to_choice[i] for i in choice_ids]
            data.append({'id': q.id, 'text': q.text, 'choices': choices_ordered})
        return Response({'attempt_id': attempt.pk, 'questions': data, 'duration_minutes': exam.duration_minutes}, status=201)


class ExamViewSetWithActions(viewsets.ModelViewSet, ExamActionsMixin):
    queryset = Exam.objects.all()
    serializer_class = ExamSerializer
    permission_classes = [IsAuthenticated]
