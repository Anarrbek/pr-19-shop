from django.test import TestCase
from django.contrib.auth.models import User
from rest_framework.test import APIClient


class AuthTest(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('admin', password='adminpass')
        self.client = APIClient()

    def test_token_and_create_student(self):
        # obtain token
        resp = self.client.post('/api/token/', {'username': 'admin', 'password': 'adminpass'}, format='json')
        self.assertEqual(resp.status_code, 200)
        access = resp.json().get('access')
        self.assertTrue(access)

        # create student using token
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')
        payload = {'username': 's2', 'password': 'pass', 'first_name': 'S', 'last_name': 'T'}
        r = self.client.post('/admin-api/create-student/', payload, format='json')
        self.assertEqual(r.status_code, 201)

    def test_token_refresh(self):
        resp = self.client.post('/api/token/', {'username': 'admin', 'password': 'adminpass'}, format='json')
        refresh = resp.json().get('refresh')
        r2 = self.client.post('/api/token/refresh/', {'refresh': refresh}, format='json')
        self.assertEqual(r2.status_code, 200)
        self.assertIn('access', r2.json())
