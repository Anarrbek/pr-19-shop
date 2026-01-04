from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
from .models import ExamAttempt, Answer, Choice


class AttemptViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ExamAttempt.objects.all()

    def get_permissions(self):
        return [IsAuthenticated()]

    @action(detail=True, methods=['post'])
    def submit(self, request, pk=None):
        attempt = get_object_or_404(ExamAttempt, pk=pk)
        # ensure student is owner
        if attempt.student.user != request.user:
            return Response({'detail': 'Not allowed'}, status=status.HTTP_403_FORBIDDEN)
        # finalize if timed out
        attempt.finalize_if_needed()
        if attempt.completed:
            return Response({'detail': 'Attempt already finished'}, status=status.HTTP_400_BAD_REQUEST)
        answers = request.data.get('answers', {})  # expected {question_id: choice_id}
        # validate questions
        qset = set(attempt.questions_order or [])
        for qid_str, choice_id in answers.items():
            qid = int(qid_str)
            if qid not in qset:
                return Response({'detail': f'Question {qid} not in attempt'}, status=status.HTTP_400_BAD_REQUEST)
            # verify choice belongs to question
            ch = Choice.objects.filter(pk=choice_id, question_id=qid).first()
            if not ch:
                return Response({'detail': f'Choice {choice_id} invalid for question {qid}'}, status=status.HTTP_400_BAD_REQUEST)
            # create or update answer
            ans, _ = Answer.objects.update_or_create(attempt=attempt, question_id=qid, defaults={'choice_id': choice_id})
        # finalize (score calculation stores counts)
        res = attempt.calculate_score()
        from django.utils import timezone
        attempt.finished_at = timezone.now()
        attempt.completed = True
        attempt.save()

        # schedule check/release of report (async)
        try:
            from .tasks import check_and_release_report
            check_and_release_report.delay(attempt.exam.id)
        except Exception:
            pass

        # Do not reveal per-student correct answers/score until exam.report_released is True
        if attempt.exam.report_released or request.user.is_staff or hasattr(request.user, 'teacher_profile'):
            return Response({'score': res['score'], 'total': attempt.total_possible(), 'correct': res['correct'], 'incorrect': res['incorrect']}, status=200)
        else:
            return Response({'detail': 'Submitted. Results will be available after the exam report is released.'}, status=200)
