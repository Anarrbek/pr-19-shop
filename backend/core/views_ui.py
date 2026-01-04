from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.views import View
from django.urls import reverse
from django.http import HttpResponse, JsonResponse
import csv
from .models import Exam, ExamAttempt, Student
from .tasks import check_and_release_report

# Root index view (convenience): redirect authenticated users based on role
def index_view(request):
    user = getattr(request, 'user', None)
    if user and user.is_authenticated:
        # teacher -> teacher dashboard
        if hasattr(user, 'teacher_profile'):
            return redirect('teacher_dashboard')
        # student -> exams UI
        if hasattr(user, 'student_profile'):
            return redirect('exams_ui')
    # anonymous or no role -> render generic index
    return render(request, 'index.html')

class LoginView(View):
    def get(self, request):
        return render(request, 'login.html')

    def post(self, request):
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect(request.GET.get('next') or reverse('exams_ui'))
        return render(request, 'login.html', {'error': 'Invalid credentials'})

class LogoutView(View):
    def post(self, request):
        logout(request)
        return redirect('/')


class StudentRegisterView(View):
    """Simple student registration view (public).
    Creates a User and Student and logs them in.
    """
    def get(self, request):
        from .models import Group
        groups = Group.objects.all()
        return render(request, 'register_student.html', {'groups': groups})

    def post(self, request):
        from django.contrib.auth.models import User
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        password2 = request.POST.get('password2', '')
        email = request.POST.get('email', '').strip()
        group_id = request.POST.get('group')
        errors = []
        if not username or not password:
            errors.append('Username and password are required')
        if password != password2:
            errors.append('Passwords do not match')
        if User.objects.filter(username=username).exists():
            errors.append('Username already taken')
        if errors:
            from .models import Group
            groups = Group.objects.all()
            return render(request, 'register_student.html', {'errors': errors, 'groups': groups, 'data': request.POST})
        u = User.objects.create_user(username, email=email)
        u.set_password(password)
        u.save()
        s = Student.objects.create(user=u)
        if group_id:
            try:
                from .models import Group
                g = Group.objects.get(pk=int(group_id))
                s.group = g
                s.save()
            except Exception:
                pass
        # auto-login and redirect to exams UI
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
        return redirect('exams_ui')

@login_required
def exams_ui(request):
    # show active exams available to the student
    try:
        student = request.user.student_profile
    except Exception:
        return render(request, 'exams_list.html', {'exams': []})
    exams = Exam.objects.filter(is_active=True, group=student.group)
    return render(request, 'exams_list.html', {'exams': exams})

@login_required
def teacher_dashboard(request):
    # require teacher role
    try:
        teacher = request.user.teacher_profile
    except Exception:
        return redirect('exams_ui')
    groups = teacher.groups.all()
    # collect exams per group
    groups_with_exams = []
    for g in groups:
        exams = g.exams.all()
        exams_with_meta = []
        for ex in exams:
            reports_count = ex.reports.count()
            exams_with_meta.append({'exam': ex, 'reports_count': reports_count, 'report_released': ex.report_released})
        groups_with_exams.append({'group': g, 'exams': exams_with_meta})
    return render(request, 'teacher_dashboard.html', {'teacher': teacher, 'groups_with_exams': groups_with_exams})

@login_required
def attempt_detail(request, pk):
    att = get_object_or_404(ExamAttempt, pk=pk)
    # ensure owner
    if att.student.user != request.user:
        return redirect('exams_ui')
    # prepare ordered questions and choices according to attempt
    questions_with_choices = []
    choices_map = att.choices_order or {}
    for qid in att.questions_order or []:
        from .models import Question, Choice
        q = Question.objects.get(pk=qid)
        # preserve order from choices_map if available
        choice_ids = choices_map.get(str(qid)) or list(q.choices.values_list('id', flat=True))
        choices_qs = Choice.objects.filter(id__in=choice_ids)
        id_to_choice = {c.id: c for c in choices_qs}
        ordered_choices = [id_to_choice[i] for i in choice_ids if i in id_to_choice]
        questions_with_choices.append({'question': q, 'choices': ordered_choices})

    data = {
        'attempt': att,
        'questions': questions_with_choices,
    }
    # if report released, attach student's report to the context
    if att.completed and att.exam.report_released:
        from .models import StudentExamReport
        rep = StudentExamReport.objects.filter(exam=att.exam, student=att.student).first()
        if rep:
            data['report'] = rep
    return render(request, 'attempt_detail.html', data)

@login_required
def leaderboard_view(request):
    from django.db.models import Sum
    # aggregate total score per student
    totals = Student.objects.filter(attempts__completed=True).annotate(total=Sum('attempts__score')).order_by('-total')[:20]
    return render(request, 'leaderboard.html', {'totals': totals})


def demo_reports(request):
    """Public demo reports page with anonymized sample data visible to everyone.
    This intentionally does NOT show real student names or emails.
    """
    # sample anonymized data (could be generated dynamically)
    sample = []
    for i in range(1, 13):
        sample.append({'student': f'Student {i}', 'correct': i % 6, 'incorrect': (5 - (i % 6)), 'score': i % 6, 'created_at': ''})
    summary = {
        'exam_title': 'Demo Exam — Overview',
        'total_students': len(sample),
        'average_score': sum(r['score'] for r in sample) / len(sample),
    }
    return render(request, 'reports_demo.html', {'sample': sample, 'summary': summary})


@login_required
def teacher_exam_reports(request, exam_id):
    """Teacher-only view to list StudentExamReport rows for a given exam with pagination."""
    from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
    from django.conf import settings
    try:
        teacher = request.user.teacher_profile
    except Exception:
        teacher = None
    exam = get_object_or_404(Exam, pk=exam_id)
    # permission: staff or teacher of at least one assigned group
    if not request.user.is_staff:
        if teacher is None:
            return redirect('exams_ui')
        teacher_group_ids = set(teacher.groups.values_list('id', flat=True))
        exam_group_ids = set(exam.groups.values_list('id', flat=True))
        if exam.group_id:
            exam_group_ids.add(exam.group_id)
        if not teacher_group_ids.intersection(exam_group_ids):
            return redirect('teacher_dashboard')
    qs = exam.reports.select_related('student__user').all()
    # optional search filter by student username or name
    q = request.GET.get('q', '').strip()
    if q:
        from django.db.models import Q
        qs = qs.filter(
            Q(student__user__username__icontains=q) |
            Q(student__user__first_name__icontains=q) |
            Q(student__user__last_name__icontains=q) |
            Q(student__user__email__icontains=q)
        )
    # optional date range filter (date strings YYYY-MM-DD)
    date_from = request.GET.get('date_from', '').strip()
    date_to = request.GET.get('date_to', '').strip()
    if date_from:
        try:
            import datetime
            from django.utils import timezone
            d = datetime.datetime.strptime(date_from, '%Y-%m-%d').date()
            start_dt = timezone.make_aware(datetime.datetime.combine(d, datetime.time.min))
            qs = qs.filter(created_at__gte=start_dt)
        except Exception:
            pass
    if date_to:
        try:
            import datetime
            from django.utils import timezone
            d = datetime.datetime.strptime(date_to, '%Y-%m-%d').date()
            end_dt = timezone.make_aware(datetime.datetime.combine(d, datetime.time.max))
            qs = qs.filter(created_at__lte=end_dt)
        except Exception:
            pass
    # sorting
    sort = request.GET.get('sort', '-created_at')
    allowed = {'score', '-score', 'created_at', '-created_at'}
    if sort not in allowed:
        sort = '-created_at'
    qs = qs.order_by(sort)

    per_page = getattr(settings, 'REPORTS_PAGE_SIZE', 25)
    paginator = Paginator(qs, per_page)
    page = request.GET.get('page', 1)
    try:
        page_obj = paginator.page(page)
    except PageNotAnInteger:
        page_obj = paginator.page(1)
    except EmptyPage:
        page_obj = paginator.page(paginator.num_pages)
    return render(request, 'teacher_exam_reports.html', {
        'exam': exam,
        'reports': page_obj.object_list,
        'paginator': paginator,
        'page_obj': page_obj,
        'q': q,
        'date_from': date_from,
        'date_to': date_to,
        'sort': sort,
    })


@login_required
def teacher_release_reports(request, exam_id):
    """Allow teacher to trigger check_and_release_report synchronously (POST only).
    Returns JSON when request is AJAX or Accept header includes application/json.
    """
    from django.contrib import messages
    try:
        teacher = request.user.teacher_profile
    except Exception:
        teacher = None
    exam = get_object_or_404(Exam, pk=exam_id)
    # permission check
    if not request.user.is_staff:
        if teacher is None:
            messages.error(request, "Not authorized to release reports")
            if request.headers.get('x-requested-with') == 'XMLHttpRequest' or 'application/json' in request.headers.get('Accept', ''):
                return JsonResponse({'released': False, 'reports_created': 0, 'message': 'Not authorized'}, status=403)
            return redirect('exams_ui')
        teacher_group_ids = set(teacher.groups.values_list('id', flat=True))
        exam_group_ids = set(exam.groups.values_list('id', flat=True))
        if exam.group_id:
            exam_group_ids.add(exam.group_id)
        if not teacher_group_ids.intersection(exam_group_ids):
            messages.error(request, "Not authorized to release reports for this exam")
            if request.headers.get('x-requested-with') == 'XMLHttpRequest' or 'application/json' in request.headers.get('Accept', ''):
                return JsonResponse({'released': False, 'reports_created': 0, 'message': 'Not authorized for this exam'}, status=403)
            return redirect('teacher_dashboard')
    if request.method != 'POST':
        if request.headers.get('x-requested-with') == 'XMLHttpRequest' or 'application/json' in request.headers.get('Accept', ''):
            return JsonResponse({'released': False, 'reports_created': 0, 'message': 'Method not allowed'}, status=405)
        return redirect('teacher_exam_reports', exam_id=exam_id)
    # run release task synchronously (robust invocation)
    try:
        fn = getattr(check_and_release_report, '__wrapped__', None)
        if fn:
            result = fn(None, exam_id)
        else:
            res = check_and_release_report.apply(args=(exam_id,))
            result = res.get()
    except Exception as e:
        try:
            res = check_and_release_report.apply(args=(exam_id,))
            result = res.get()
        except Exception as ee:
            if request.headers.get('x-requested-with') == 'XMLHttpRequest' or 'application/json' in request.headers.get('Accept', ''):
                return JsonResponse({'released': False, 'reports_created': 0, 'message': str(ee)}, status=500)
            messages.error(request, f"Release failed: {ee}")
            return redirect('teacher_exam_reports', exam_id=exam_id)
    # prepare response
    released = bool(result and result.get('released'))
    reports_created = int(result.get('reports_created', 0)) if result else 0
    message = result.get('message') if result and 'message' in result else (f"Reports released: {reports_created}" if released else str(result))
    if request.headers.get('x-requested-with') == 'XMLHttpRequest' or 'application/json' in request.headers.get('Accept', ''):
        return JsonResponse({'released': released, 'reports_created': reports_created, 'message': message})
    # show message and redirect for normal requests
    if released:
        messages.success(request, message)
    else:
        messages.info(request, message)
    return redirect('teacher_exam_reports', exam_id=exam_id)


@login_required
def teacher_exam_reports_csv(request, exam_id):
    """CSV export of reports for a given exam (same permissions as the HTML view)."""
    try:
        teacher = request.user.teacher_profile
    except Exception:
        teacher = None
    exam = get_object_or_404(Exam, pk=exam_id)
    if not request.user.is_staff:
        if teacher is None:
            return redirect('exams_ui')
        teacher_group_ids = set(teacher.groups.values_list('id', flat=True))
        exam_group_ids = set(exam.groups.values_list('id', flat=True))
        if exam.group_id:
            exam_group_ids.add(exam.group_id)
        if not teacher_group_ids.intersection(exam_group_ids):
            return redirect('teacher_dashboard')
    # Apply same filters as HTML view if present
    qs = exam.reports.select_related('student__user').all()
    q = request.GET.get('q', '').strip()
    if q:
        from django.db.models import Q
        qs = qs.filter(
            Q(student__user__username__icontains=q) |
            Q(student__user__first_name__icontains=q) |
            Q(student__user__last_name__icontains=q) |
            Q(student__user__email__icontains=q)
        )
    date_from = request.GET.get('date_from', '').strip()
    date_to = request.GET.get('date_to', '').strip()
    if date_from:
        try:
            import datetime
            from django.utils import timezone
            d = datetime.datetime.strptime(date_from, '%Y-%m-%d').date()
            start_dt = timezone.make_aware(datetime.datetime.combine(d, datetime.time.min))
            qs = qs.filter(created_at__gte=start_dt)
        except Exception:
            pass
    if date_to:
        try:
            import datetime
            from django.utils import timezone
            d = datetime.datetime.strptime(date_to, '%Y-%m-%d').date()
            end_dt = timezone.make_aware(datetime.datetime.combine(d, datetime.time.max))
            qs = qs.filter(created_at__lte=end_dt)
        except Exception:
            pass
    sort = request.GET.get('sort', '-created_at')
    allowed = {'score', '-score', 'created_at', '-created_at'}
    if sort not in allowed:
        sort = '-created_at'
    qs = qs.order_by(sort)

    resp = HttpResponse(content_type='text/csv')
    resp['Content-Disposition'] = f'attachment; filename="exam_{exam_id}_reports.csv"'
    writer = csv.writer(resp)
    writer.writerow(['username', 'full_name', 'correct', 'incorrect', 'score', 'created_at'])
    for r in qs:
        writer.writerow([r.student.user.username, r.student.user.get_full_name(), r.correct, r.incorrect, r.score, r.created_at.isoformat()])
    return resp
