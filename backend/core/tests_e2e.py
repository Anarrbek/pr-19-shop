import unittest
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.urls import reverse
from django.contrib.auth.models import User
from .models import Teacher, Student, Group, Exam, ExamAttempt, Direction, Course
from django.utils import timezone

try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
except Exception:
    webdriver = None

class TeacherDashboardE2ETest(StaticLiveServerTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if webdriver is None:
            raise unittest.SkipTest('Selenium not installed')
        # try to start headless chrome; if unavailable, skip
        try:
            opts = Options()
            opts.add_argument('--headless=new')
            opts.add_argument('--no-sandbox')
            opts.add_argument('--disable-gpu')
            cls.browser = webdriver.Chrome(options=opts)
            cls.browser.implicitly_wait(2)
        except Exception as e:
            raise unittest.SkipTest(f'WebDriver not available: {e}')

    @classmethod
    def tearDownClass(cls):
        try:
            cls.browser.quit()
        except Exception:
            pass
        super().tearDownClass()

    def setUp(self):
        d = Direction.objects.create(name='D1')
        c = Course.objects.create(title='C1', direction=d)
        g = Group.objects.create(name='G1', course=c)
        self.teacher_user = User.objects.create_user('teacher2', password='pass')
        self.teacher = Teacher.objects.create(user=self.teacher_user)
        self.teacher.groups.add(g)
        self.student_user = User.objects.create_user('stu2', password='pass')
        self.student = Student.objects.create(user=self.student_user, group=g)
        self.exam = Exam.objects.create(title='E2E Exam', duration_minutes=10, is_active=False, course=c, group=g)
        self.exam.groups.add(g)
        # a completed attempt to ensure report creation
        ExamAttempt.objects.create(exam=self.exam, student=self.student, completed=True, score=4)

    def test_generate_reports_via_ui(self):
        # open login page and login
        self.browser.get(self.live_server_url + reverse('login'))
        self.browser.find_element(By.NAME, 'username').send_keys('teacher2')
        self.browser.find_element(By.NAME, 'password').send_keys('pass')
        self.browser.find_element(By.CSS_SELECTOR, 'button[type=submit]').click()
        # navigate to dashboard
        self.browser.get(self.live_server_url + reverse('teacher_dashboard'))
        # find release button
        btn = self.browser.find_element(By.CSS_SELECTOR, '.release-btn')
        btn.click()
        # confirm modal
        WebDriverWait(self.browser, 5).until(EC.visibility_of_element_located((By.ID, 'confirm-modal')))
        self.browser.find_element(By.ID, 'confirm-yes').click()
        # wait for badge to update
        badge = WebDriverWait(self.browser, 5).until(
            EC.text_to_be_present_in_element((By.CSS_SELECTOR, '#reports-badge-{}'.format(self.exam.pk)), 'Released')
        )
        # verify report exists
        from .models import StudentExamReport
        count = StudentExamReport.objects.filter(exam=self.exam).count()
        self.assertGreaterEqual(count, 1)
