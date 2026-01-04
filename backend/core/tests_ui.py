from django.test import TestCase
from django.contrib.auth.models import User
from .models import Direction, Course, Group, Teacher, Student, Question, Choice, Exam

class UITest(TestCase):
    def setUp(self):
        self.dir = Direction.objects.create(name='UI')
        self.course = Course.objects.create(title='All', direction=self.dir)
        tuser = User.objects.create_user('t', password='p')
        self.teacher = Teacher.objects.create(user=tuser)
        self.group = Group.objects.create(name='G1', course=self.course, teacher=self.teacher)
        suser = User.objects.create_user('s', password='p')
        self.s = Student.objects.create(user=suser, group=self.group)
        for i in range(1, 6):
            q = Question.objects.create(course=self.course, text=f'Q{i}')
            Choice.objects.create(question=q, text='A', is_correct=True)
            Choice.objects.create(question=q, text='B', is_correct=False)
        self.exam = Exam.objects.create(course=self.course, group=self.group, questions_count=5, duration_minutes=1, is_active=True)

    def test_login_and_exams_list(self):
        r = self.client.get('/login/')
        self.assertEqual(r.status_code, 200)
        r = self.client.post('/login/', {'username': 's', 'password': 'p'})
        self.assertEqual(r.status_code, 302)
        r = self.client.get('/exams-ui/')
        self.assertEqual(r.status_code, 200)
        self.assertIn('Available Exams', r.content.decode())

    def test_start_and_open_attempt(self):
        self.client.login(username='s', password='p')
        r1 = self.client.post(f'/exams/{self.exam.id}/start/')
        self.assertEqual(r1.status_code, 201)
        data = r1.json()
        att_id = data['attempt_id']
        r = self.client.get(f'/attempts/{att_id}/')
        self.assertEqual(r.status_code, 200)
        self.assertIn('Time left', r.content.decode())

    def test_teacher_dashboard(self):
        # create a teacher user and login
        tuser = User.objects.create_user('tt', password='p')
        teacher = Teacher.objects.create(user=tuser)
        g = Group.objects.create(name='TGroup', course=self.course, teacher=teacher)
        ex = Exam.objects.create(course=self.course, group=g, questions_count=5, duration_minutes=15, is_active=True)
        self.client.login(username='tt', password='p')
        r = self.client.get('/teacher/')
        self.assertEqual(r.status_code, 200)
        body = r.content.decode()
        self.assertIn('Teacher Dashboard', body)
        self.assertIn('TGroup', body)
        self.assertIn(str(ex.duration_minutes), body)
