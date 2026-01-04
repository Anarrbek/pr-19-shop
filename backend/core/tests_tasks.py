from django.test import TestCase
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta
from .models import Direction, Course, Group, Teacher, Student, Question, Choice, Exam, ExamAttempt
from core.tasks import finalize_timed_out_attempts

class TasksTest(TestCase):
    def setUp(self):
        self.dir = Direction.objects.create(name='Ops')
        self.course = Course.objects.create(title='All', direction=self.dir)
        tuser = User.objects.create_user('t', password='p')
        self.teacher = Teacher.objects.create(user=tuser)
        self.group = Group.objects.create(name='G1', course=self.course, teacher=self.teacher)
        su = User.objects.create_user('s', password='p')
        self.s = Student.objects.create(user=su, group=self.group)
        # create a small question pool
        for i in range(1, 6):
            q = Question.objects.create(course=self.course, text=f'Q{i}')
            Choice.objects.create(question=q, text='A', is_correct=True)
            Choice.objects.create(question=q, text='B', is_correct=False)
        self.exam = Exam.objects.create(course=self.course, group=self.group, questions_count=5, duration_minutes=1, is_active=True)

    def test_finalize_timed_out_attempts_task(self):
        # start an attempt and backdate it to simulate timeout
        att = ExamAttempt.objects.create(exam=self.exam, student=self.s)
        att.started_at = timezone.now() - timedelta(minutes=2)
        att.save()
        self.assertFalse(att.completed)
        # run task
        res = finalize_timed_out_attempts.run()
        self.assertIsInstance(res, dict)
        # reload
        att.refresh_from_db()
        self.assertTrue(att.completed)
        self.assertIsNotNone(att.finished_at)
