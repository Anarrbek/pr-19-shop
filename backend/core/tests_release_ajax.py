from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User
from .models import Teacher, Student, Group, Exam, ExamAttempt, StudentExamReport
from django.utils import timezone

class ReleaseAjaxTest(TestCase):
    def setUp(self):
        # create teacher, group, student, exam and a completed attempt
        self.client = Client()
        self.teacher_user = User.objects.create_user('teacher1', password='pass')
        self.teacher = Teacher.objects.create(user=self.teacher_user)
        from .models import Direction, Course
        d = Direction.objects.create(name='D1')
        c = Course.objects.create(title='C1', direction=d)
        g = Group.objects.create(name='G1', course=c)
        self.teacher.groups.add(g)
        self.student_user = User.objects.create_user('stu1', password='pass')
        self.student = Student.objects.create(user=self.student_user, group=g)
        self.exam = Exam.objects.create(title='AJAX Exam', duration_minutes=10, is_active=False, course=c, group=g)
        self.exam.groups.add(g)
        # create a completed attempt that should produce a report
        att = ExamAttempt.objects.create(exam=self.exam, student=self.student, completed=True, score=5)

    def test_ajax_release_creates_reports(self):
        # login as teacher
        self.client.login(username='teacher1', password='pass')
        url = reverse('teacher_exam_release', args=(self.exam.pk,))
        resp = self.client.post(url, HTTP_X_REQUESTED_WITH='XMLHttpRequest', HTTP_ACCEPT='application/json')
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn('released', data)
        self.assertIn('reports_created', data)
        # check DB for created reports
        count = StudentExamReport.objects.filter(exam=self.exam).count()
        self.assertEqual(count, data.get('reports_created', 0))