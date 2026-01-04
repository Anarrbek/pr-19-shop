from django.test import TestCase
from django.contrib.auth.models import User

from .models import Student, Teacher, Group, Course, Direction

class RootViewTest(TestCase):
    def test_root_returns_index(self):
        r = self.client.get('/')
        self.assertEqual(r.status_code, 200)
        body = r.content.decode()
        self.assertIn('ProjectZSH', body)
        # navigation from base should be visible
        self.assertIn('Login', body)
        self.assertIn('Exams', body)

    def test_accounts_login_alias(self):
        r = self.client.get('/accounts/login/')
        self.assertEqual(r.status_code, 200)
        body = r.content.decode()
        self.assertIn('Login', body)

    def _create_student_user(self):
        u = User.objects.create_user('stu1', password='pass')
        # create minimal course/group to attach student
        d = Direction.objects.create(name='D')
        c = Course.objects.create(title='C', direction=d)
        g = Group.objects.create(name='G', course=c)
        Student.objects.create(user=u, group=g)
        return u

    def _create_teacher_user(self):
        u = User.objects.create_user('tch1', password='pass')
        Teacher.objects.create(user=u)
        return u

    def test_root_redirects_for_student(self):
        u = self._create_student_user()
        self.client.login(username='stu1', password='pass')
        r = self.client.get('/')
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r.url.endswith('/exams-ui/'))

    def test_root_redirects_for_teacher(self):
        u = self._create_teacher_user()
        self.client.login(username='tch1', password='pass')
        r = self.client.get('/')
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r.url.endswith('/teacher/'))
