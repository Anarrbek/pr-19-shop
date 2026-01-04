from django.test import TestCase


class HealthTest(TestCase):
    def test_health(self):
        resp = self.client.get('/health/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {'status': 'ok'})
