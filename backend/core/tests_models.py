from django.test import TestCase
from django.contrib.auth.models import User
from .models import Direction, Course, Group, Teacher, Student, Question, Choice, Exam, ExamAttempt, Answer

class ModelsTest(TestCase):
    def setUp(self):
        self.dir = Direction.objects.create(name='Python')
        self.course = Course.objects.create(title='Django', direction=self.dir)
        self.teacher_user = User.objects.create_user('t1', password='pass')
        self.teacher = Teacher.objects.create(user=self.teacher_user)
        self.group = Group.objects.create(name='P-1', course=self.course, teacher=self.teacher)
        self.student_user = User.objects.create_user('s1', password='pass')
        self.student = Student.objects.create(user=self.student_user, group=self.group)

        # questions
        for i in range(1, 6):
            q = Question.objects.create(course=self.course, text=f'Question {i}')
            Choice.objects.create(question=q, text='Yes', is_correct=(i % 2 == 0))
            Choice.objects.create(question=q, text='No', is_correct=(i % 2 == 1))

        self.exam = Exam.objects.create(course=self.course, group=self.group, questions_count=5)

    def test_attempt_and_scoring(self):
        attempt = ExamAttempt.objects.create(exam=self.exam, student=self.student)
        # submit answers: choose first choice for every question
        for q in Question.objects.filter(course=self.course):
            c = q.choices.first()
            Answer.objects.create(attempt=attempt, question=q, choice=c)
        score = attempt.calculate_score()
        # since correct choices alternate, score should be number of even i answers (i=2,4) -> 2
        self.assertEqual(score, 2)
