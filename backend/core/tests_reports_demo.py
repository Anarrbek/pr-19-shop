from django.test import TestCase

class DemoReportsTest(TestCase):
    def test_demo_reports_page_accessible(self):
        r = self.client.get('/reports/demo/')
        self.assertEqual(r.status_code, 200)
        body = r.content.decode()
        self.assertIn('Public Demo Reports', body)
        self.assertIn('Demo Exam', body)
