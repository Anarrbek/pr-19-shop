from django.test import TestCase
from django.contrib.auth.models import User
from rest_framework.test import APIClient
from .models import Direction, Course, Group, Teacher


class ApiPermissionsTest(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('admin', password='admin')
        self.teacher_user = User.objects.create_user('t1', password='pass')
        self.teacher = Teacher.objects.create(user=self.teacher_user)
        self.client = APIClient()

        self.dir = Direction.objects.create(name='Frontend')

    def test_admin_can_create_course(self):
        self.client.force_authenticate(user=self.admin)
        resp = self.client.post('/courses/', {'title': 'JS', 'direction_id': self.dir.id}, format='json')
        self.assertEqual(resp.status_code, 201)

    def test_teacher_cannot_create_course(self):
        self.client.force_authenticate(user=self.teacher_user)
        resp = self.client.post('/courses/', {'title': 'JS', 'direction_id': self.dir.id}, format='json')
        self.assertIn(resp.status_code, (403, 401))

    def test_teacher_sees_own_groups_only(self):
        c = Course.objects.create(title='React', direction=self.dir)
        g1 = Group.objects.create(name='G1', course=c, teacher=self.teacher)
        g2 = Group.objects.create(name='G2', course=c)
        self.client.force_authenticate(user=self.teacher_user)
        r = self.client.get('/groups/')
        self.assertEqual(r.status_code, 200)
        data = r.json()
        # support paginated responses
        if isinstance(data, dict) and 'results' in data:
            items = data['results']
        else:
            items = data
        ids = [g['id'] for g in items]
        self.assertIn(g1.id, ids)
        self.assertNotIn(g2.id, ids)
