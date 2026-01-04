from django.test import TestCase
from django.contrib.auth.models import User
from rest_framework.test import APIClient
from .models import Direction, Course, Group, Student


class AdminApiTest(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('admin', password='admin')
        self.client = APIClient()
        self.client.force_authenticate(self.admin)
        self.dir = Direction.objects.create(name='Backend')
        self.course = Course.objects.create(title='Core', direction=self.dir)
        self.group = Group.objects.create(name='B-1', course=self.course)

    def test_create_student_via_students_endpoint(self):
        payload = {'username': 'stu1', 'password': 'p', 'first_name': 'A', 'last_name': 'B', 'group': self.group.id}
        r = self.client.post('/students/', payload, format='json')
        self.assertEqual(r.status_code, 201)

    def test_students_pagination(self):
        for i in range(60):
            User.objects.create_user(f'st{i}', password='p')
            Student.objects.create(user=User.objects.get(username=f'st{i}'))
        r = self.client.get('/students/')
        self.assertEqual(r.status_code, 200)
        data = r.json()
        # paginated response contains 'results'
        self.assertIn('results', data)
        self.assertEqual(len(data['results']), 25)
