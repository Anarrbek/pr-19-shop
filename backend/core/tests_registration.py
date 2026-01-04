from django.test import TestCase
from django.contrib.auth.models import User
from .models import Direction, Course, Group, Student

class RegistrationTest(TestCase):
    def setUp(self):
        d = Direction.objects.create(name='D')
        c = Course.objects.create(title='C', direction=d)
        self.group = Group.objects.create(name='G', course=c)

    def test_get_register_student(self):
        r = self.client.get('/register/student/')
        self.assertEqual(r.status_code, 200)
        self.assertIn('Register as a Student', r.content.decode())

    def test_post_register_student(self):
        data = {'username': 'newstu', 'password': 'pass123', 'password2': 'pass123', 'email': 's@example.com', 'group': str(self.group.id)}
        r = self.client.post('/register/student/', data)
        # should redirect to exams UI
        self.assertEqual(r.status_code, 302)
        self.assertTrue(User.objects.filter(username='newstu').exists())
        u = User.objects.get(username='newstu')
        self.assertTrue(hasattr(u, 'student_profile'))
