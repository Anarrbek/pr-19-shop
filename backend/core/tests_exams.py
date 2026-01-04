from django.test import TestCase
from django.contrib.auth.models import User
from rest_framework.test import APIClient
from .models import Direction, Course, Group, Teacher, Student, Question, Choice, Exam


class ExamFlowTest(TestCase):
    def setUp(self):
        self.dir = Direction.objects.create(name='Fullstack')
        self.course = Course.objects.create(title='All', direction=self.dir)
        # teacher and group
        tuser = User.objects.create_user('t', password='p')
        self.teacher = Teacher.objects.create(user=tuser)
        self.group = Group.objects.create(name='G1', course=self.course, teacher=self.teacher)
        # students
        s1u = User.objects.create_user('s1', password='p')
        s2u = User.objects.create_user('s2', password='p')
        self.s1 = Student.objects.create(user=s1u, group=self.group)
        self.s2 = Student.objects.create(user=s2u, group=self.group)
        # questions pool
        for i in range(1, 101):
            q = Question.objects.create(course=self.course, text=f'Q{i}')
            # two choices, one correct on even
            Choice.objects.create(question=q, text='A', is_correct=(i % 2 == 0))
            Choice.objects.create(question=q, text='B', is_correct=(i % 2 == 1))
        self.exam = Exam.objects.create(course=self.course, group=self.group, questions_count=30, duration_minutes=1, is_active=True)
        self.client = APIClient()

    def test_students_get_unique_question_sets_and_can_submit(self):
        # s1 starts
        self.client.force_authenticate(user=self.s1.user)
        r1 = self.client.post(f'/exams/{self.exam.id}/start/')
        self.assertEqual(r1.status_code, 201)
        data1 = r1.json()
        self.assertEqual(len(data1['questions']), 30)
        att1 = data1['attempt_id']

        # s2 starts
        self.client.force_authenticate(user=self.s2.user)
        r2 = self.client.post(f'/exams/{self.exam.id}/start/')
        self.assertEqual(r2.status_code, 201)
        data2 = r2.json()
        self.assertEqual(len(data2['questions']), 30)
        att2 = data2['attempt_id']

        # question sets differ (very likely) — test they are not identical
        qset1 = {q['id'] for q in data1['questions']}
        qset2 = {q['id'] for q in data2['questions']}
        self.assertNotEqual(qset1, qset2)

        # submit s1 answers: pick first choice for each question
        answers = {str(q['id']): q['choices'][0]['id'] for q in data1['questions']}
        # authenticate as s1 (start was done earlier by s1, then client used s2). Re-authenticate.
        self.client.force_authenticate(user=self.s1.user)
        rsub = self.client.post(f'/attempts/{att1}/submit/', {'answers': answers}, format='json')
        self.assertEqual(rsub.status_code, 200)
        res = rsub.json()
        self.assertIn('score', res)
        self.assertEqual(res['total'], 30)

    def test_cannot_start_if_not_in_group(self):
        # create other group and student
        other_course = Course.objects.create(title='Other', direction=self.dir)
        g2 = Group.objects.create(name='G2', course=other_course)
        un = User.objects.create_user('outs', password='p')
        s_out = Student.objects.create(user=un, group=g2)
        self.client.force_authenticate(user=s_out.user)
        r = self.client.post(f'/exams/{self.exam.id}/start/')
        self.assertEqual(r.status_code, 403)

    def test_prevent_multiple_attempts(self):
        self.client.force_authenticate(user=self.s1.user)
        r1 = self.client.post(f'/exams/{self.exam.id}/start/')
        self.assertEqual(r1.status_code, 201)
        r2 = self.client.post(f'/exams/{self.exam.id}/start/')
        self.assertEqual(r2.status_code, 400)

    def test_timeout_auto_finalizes_and_blocks_submit(self):
        # start attempt
        self.client.force_authenticate(user=self.s1.user)
        r1 = self.client.post(f'/exams/{self.exam.id}/start/')
        self.assertEqual(r1.status_code, 201)
        data1 = r1.json()
        att_id = data1['attempt_id']
        # backdate started_at to simulate timeout
        from django.utils import timezone
        from datetime import timedelta
        from .models import ExamAttempt
        att = ExamAttempt.objects.get(pk=att_id)
        att.started_at = timezone.now() - timedelta(minutes=2)
        att.save()
        # time remaining should be 0
        self.assertEqual(att.time_remaining_seconds(), 0)
        # submitting now should be rejected because auto-finalized
        answers = {str(q['id']): q['choices'][0]['id'] for q in data1['questions']}
        rsub = self.client.post(f'/attempts/{att_id}/submit/', {'answers': answers}, format='json')
        self.assertEqual(rsub.status_code, 400)
        self.assertIn('Attempt already finished', rsub.json().get('detail', ''))
