from celery import shared_task
from django.utils import timezone
from .models import ExamAttempt, Exam, StudentExamReport, Student
from django.db.models import Count

@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def finalize_timed_out_attempts(self):
    """Finalize any attempts that have timed out.
    This iterates incomplete attempts and calls their finalize_if_needed() helper.
    """
    now = timezone.now()
    qs = ExamAttempt.objects.filter(completed=False).exclude(started_at__isnull=True)
    finalized = 0
    for att in qs:
        att.finalize_if_needed()
        finalized += 1
    return {'finalized': finalized}


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def check_and_release_report(self, exam_id):
    """Check if all students in exam groups finished and release report if so.
    Create StudentExamReport entries for each student and mark exam.report_released.
    """
    exam = Exam.objects.select_related('course').prefetch_related('groups', 'groups__students').get(pk=exam_id)
    # gather students from exam.groups (if none set, fall back to exam.group)
    groups = list(exam.groups.all()) or [exam.group] if exam.group_id else []
    students_qs = Student.objects.filter(group__in=groups).distinct()
    students = list(students_qs)
    if not students:
        return {'released': False, 'reason': 'no students'}
    # check that each student has a completed attempt for this exam
    total_students = len(students)
    completed_count = ExamAttempt.objects.filter(exam=exam, student__in=students, completed=True).values('student').distinct().count()
    if completed_count < total_students:
        return {'released': False, 'reason': 'not_all_completed', 'completed': completed_count, 'total': total_students}

    # generate reports per student
    created = 0
    from django.core.mail import send_mail
    for s in students:
        att = ExamAttempt.objects.filter(exam=exam, student=s).first()
        if not att:
            # should not happen since we checked completed_count
            continue
        stats = att.calculate_score()  # returns dict with score, correct, incorrect
        obj, _ = StudentExamReport.objects.update_or_create(
            exam=exam, student=s,
            defaults={'correct': stats['correct'], 'incorrect': stats['incorrect'], 'score': stats['score']}
        )
        # send simple email notification (uses configured EMAIL_BACKEND)
        try:
            send_mail(
                subject=f"Exam {exam} results available",
                message=f"Your results for exam {exam}: correct={stats['correct']}, incorrect={stats['incorrect']}, score={stats['score']}",
                from_email=None,
                recipient_list=[s.user.email] if s.user.email else [],
                fail_silently=True,
            )
        except Exception:
            pass
        created += 1
    # mark exam as released
    from django.utils import timezone
    exam.report_released = True
    exam.report_released_at = timezone.now()
    exam.save()
    return {'released': True, 'reports_created': created}
