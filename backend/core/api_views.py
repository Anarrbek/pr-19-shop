from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from .models import StudentExamReport, Exam

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def exam_report(request, pk):
    exam = Exam.objects.get(pk=pk)
    # only students in exam groups or teachers/staff can get report
    user = request.user
    if hasattr(user, 'teacher_profile') or user.is_staff:
        # return all reports
        reps = StudentExamReport.objects.filter(exam=exam)
        data = [{'student': r.student.user.username, 'score': r.score, 'correct': r.correct, 'incorrect': r.incorrect} for r in reps]
        return Response({'released': exam.report_released, 'reports': data})
    # student
    try:
        student = user.student_profile
    except Exception:
        return Response({'detail': 'Not allowed'}, status=403)
    # check student in groups
    groups = list(exam.groups.all()) or [exam.group] if exam.group_id else []
    if student.group not in groups:
        return Response({'detail': 'Not allowed'}, status=403)
    if not exam.report_released:
        return Response({'released': False, 'detail': 'Report not released yet'})
    rep = StudentExamReport.objects.filter(exam=exam, student=student).first()
    if not rep:
        return Response({'detail': 'Report not found'}, status=404)
    return Response({'released': True, 'report': {'score': rep.score, 'correct': rep.correct, 'incorrect': rep.incorrect}})
