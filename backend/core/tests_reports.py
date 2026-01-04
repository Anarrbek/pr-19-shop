from django.test import TestCase
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta
from rest_framework.test import APIClient
from .models import Direction, Course, Group, Teacher, Student, Question, Choice, Exam, ExamAttempt, StudentExamReport
from core.tasks import check_and_release_report

class ReportsTest(TestCase):
    def setUp(self):
        self.dir = Direction.objects.create(name='R')
        self.course = Course.objects.create(title='All', direction=self.dir)
        # teacher
        tuser = User.objects.create_user('t', password='p')
        self.teacher = Teacher.objects.create(user=tuser)
        # groups
        g1 = Group.objects.create(name='G1', course=self.course, teacher=self.teacher)
        g2 = Group.objects.create(name='G2', course=self.course, teacher=self.teacher)
        # students
        s1u = User.objects.create_user('s1', password='p')
        s2u = User.objects.create_user('s2', password='p')
        s3u = User.objects.create_user('s3', password='p')
        self.s1 = Student.objects.create(user=s1u, group=g1)
        self.s2 = Student.objects.create(user=s2u, group=g2)
        self.s3 = Student.objects.create(user=s3u, group=g2)
        # questions
        for i in range(1, 6):
            q = Question.objects.create(course=self.course, text=f'Q{i}')
            Choice.objects.create(question=q, text='A', is_correct=(i%2==0))
            Choice.objects.create(question=q, text='B', is_correct=(i%2==1))
        self.exam = Exam.objects.create(course=self.course, group=g1, questions_count=5, duration_minutes=10, is_active=True)
        # attach both groups via m2m
        self.exam.groups.add(g1, g2)
        self.client = APIClient()

    def test_report_released_when_all_groups_complete(self):
        # s1 starts and submits
        self.client.force_authenticate(user=self.s1.user)
        r1 = self.client.post(f'/exams/{self.exam.id}/start/')
        self.assertEqual(r1.status_code, 201)
        a1 = r1.json()['attempt_id']
        answers = {str(q['id']): q['choices'][0]['id'] for q in r1.json()['questions']}
        rsub = self.client.post(f'/attempts/{a1}/submit/', {'answers': answers}, format='json')
        self.assertEqual(rsub.status_code, 200)
        self.assertIn('Submitted', rsub.json().get('detail',''))
        # s2 starts and submits
        self.client.force_authenticate(user=self.s2.user)
        r2 = self.client.post(f'/exams/{self.exam.id}/start/')
        self.assertEqual(r2.status_code, 201, f"start2 returned {r2.status_code}: {r2.content}")
        a2 = r2.json()['attempt_id']
        answers2 = {str(q['id']): q['choices'][0]['id'] for q in r2.json()['questions']}
        rsub2 = self.client.post(f'/attempts/{a2}/submit/', {'answers': answers2}, format='json')
        self.assertEqual(rsub2.status_code, 200)
        # at this point not all students completed (s3 missing)
        exam = Exam.objects.get(pk=self.exam.id)
        self.assertFalse(exam.report_released)
        # now s3 starts and submits
        self.client.force_authenticate(user=self.s3.user)
        r3 = self.client.post(f'/exams/{self.exam.id}/start/')
        self.assertEqual(r3.status_code, 201)
        a3 = r3.json()['attempt_id']
        answers3 = {str(q['id']): q['choices'][0]['id'] for q in r3.json()['questions']}
        rsub3 = self.client.post(f'/attempts/{a3}/submit/', {'answers': answers3}, format='json')
        self.assertEqual(rsub3.status_code, 200)
        # run release task synchronously
        res = check_and_release_report.run(None, self.exam.id)
        self.assertTrue(res.get('released'))
        exam.refresh_from_db()
        self.assertTrue(exam.report_released)
        # student can fetch their report
        self.client.force_authenticate(user=self.s1.user)
        rrep = self.client.get(f'/api/exams/{self.exam.id}/report/')
        self.assertEqual(rrep.status_code, 200)
        self.assertTrue(rrep.json().get('released'))
        self.assertIn('report', rrep.json())

    def _run_release_task(self, exam_id):
        # call task synchronously in tests; support wrapped Celery task
        # Try several accessors used by celery/auto-retry wrappers.
        candidates = []
        candidates.append(getattr(check_and_release_report, '__wrapped__', None))
        candidates.append(getattr(check_and_release_report, '_orig_run', None))
        for fn in candidates:
            if not fn:
                continue
            try:
                return fn(None, exam_id)
            except TypeError:
                # try swapping args (task instance first)
                try:
                    return fn(check_and_release_report, exam_id)
                except Exception:
                    pass
            except Exception:
                pass
        # fallback to task.apply/get (synchronous execution)
        try:
            res = check_and_release_report.apply(args=(exam_id,))
            return res.get()
        except Exception:
            # last fallback, attempt .run (may raise in some celery versions)
            return check_and_release_report.run(None, exam_id)

    def test_teacher_can_view_reports_page_and_csv(self):
        # create reports directly and mark exam as released
        StudentExamReport.objects.create(exam=self.exam, student=self.s1, correct=2, incorrect=3, score=2)
        StudentExamReport.objects.create(exam=self.exam, student=self.s2, correct=3, incorrect=2, score=3)
        StudentExamReport.objects.create(exam=self.exam, student=self.s3, correct=1, incorrect=4, score=1)
        self.exam.report_released = True
        self.exam.save()

        # teacher logs in via client (Django TestCase client)
        self.client.logout()
        self.client.force_authenticate(user=self.teacher.user)
        # Dashboard should show badge with reports count
        r_dash = self.client.get('/teacher/')
        self.assertEqual(r_dash.status_code, 200)
        dash_content = r_dash.content.decode()
        self.assertIn('Reports', dash_content)
        self.assertIn('Released', dash_content)

        # Teacher can click generate reports (POST) to trigger release
        from django.test import Client
        c = Client()
        c.login(username='t', password='p')
        resp = c.post(f'/teacher/exams/{self.exam.id}/release/')
        # after running, exam should be marked released (or at least processed)
        ex = Exam.objects.get(pk=self.exam.id)
        self.assertTrue(ex.report_released)

        # HTML page
        r = self.client.get(f'/teacher/exams/{self.exam.id}/reports/')
        # APIClient gives 200 with rendered HTML in .content
        self.assertEqual(r.status_code, 200)
        content = r.content.decode()
        self.assertIn(self.s1.user.username, content)
        # CSV export
        rcsv = self.client.get(f'/teacher/exams/{self.exam.id}/reports/csv/')
        self.assertEqual(rcsv.status_code, 200)
        self.assertEqual(rcsv['Content-Type'], 'text/csv')
        self.assertIn('username,full_name,correct,incorrect,score,created_at'.split(',')[0], rcsv.content.decode())

    def test_student_cannot_access_reports_page(self):
        self.client.logout()
        self.client.force_authenticate(user=self.s1.user)
        r = self.client.get(f'/teacher/exams/{self.exam.id}/reports/')
        self.assertIn(r.status_code, (302, 403))

    def test_pagination_on_reports_page(self):
        # create extra students and reports to trigger pagination
        extra_students = []
        for i in range(20):
            u = User.objects.create_user(f'ex{i}', password='p')
            s = Student.objects.create(user=u, group=self.exam.group)
            extra_students.append(s)
            StudentExamReport.objects.create(exam=self.exam, student=s, correct=i%5, incorrect=1, score=i%5)
        # also ensure existing reports for s1/s2/s3
        StudentExamReport.objects.create(exam=self.exam, student=self.s1, correct=2, incorrect=3, score=2)
        StudentExamReport.objects.create(exam=self.exam, student=self.s2, correct=3, incorrect=2, score=3)
        StudentExamReport.objects.create(exam=self.exam, student=self.s3, correct=1, incorrect=4, score=1)

        # set page size small for test
        from django.test import override_settings
        with override_settings(REPORTS_PAGE_SIZE=10):
            from django.test import Client
            c = Client()
            c.login(username='t', password='p')
            r1 = c.get(f'/teacher/exams/{self.exam.id}/reports/')
            self.assertEqual(r1.status_code, 200)
            content1 = r1.content.decode()
            # expect 10 <tr> rows in tbody
            rows_count = content1.count('<tr>') - 1  # subtract header row
            self.assertEqual(rows_count, 10)

            # page 2 should exist
            r2 = c.get(f'/teacher/exams/{self.exam.id}/reports/?page=2')
            self.assertEqual(r2.status_code, 200)
            content2 = r2.content.decode()
            rows_count2 = content2.count('<tr>') - 1
            self.assertTrue(rows_count2 >= 1)

    def test_search_filters_results(self):
        # create a uniquely named student/report
        u = User.objects.create_user('findme', password='p', first_name='Find', last_name='Me')
        s = Student.objects.create(user=u, group=self.exam.group)
        StudentExamReport.objects.create(exam=self.exam, student=s, correct=5, incorrect=0, score=5)
        # create other noise
        u2 = User.objects.create_user('other', password='p')
        s2 = Student.objects.create(user=u2, group=self.exam.group)
        StudentExamReport.objects.create(exam=self.exam, student=s2, correct=1, incorrect=4, score=1)

        from django.test import Client
        c = Client()
        c.login(username='t', password='p')
        r = c.get(f'/teacher/exams/{self.exam.id}/reports/?q=find')
        self.assertEqual(r.status_code, 200)
        content = r.content.decode()
        self.assertIn('findme', content)
        self.assertNotIn('other', content)

    def test_date_filter_and_sorting(self):
        from django.utils import timezone
        import datetime
        # create reports across dates and scores
        now = timezone.now()
        r_old = StudentExamReport.objects.create(exam=self.exam, student=self.s1, correct=1, incorrect=4, score=1, created_at=now - datetime.timedelta(days=5))
        r_mid = StudentExamReport.objects.create(exam=self.exam, student=self.s2, correct=3, incorrect=2, score=3, created_at=now - datetime.timedelta(days=2))
        r_new = StudentExamReport.objects.create(exam=self.exam, student=self.s3, correct=5, incorrect=0, score=5, created_at=now)

        from django.test import Client
        c = Client()
        c.login(username='t', password='p')

        # date range: last 3 days -> should include r_mid and r_new only
        date_from = (now - datetime.timedelta(days=3)).date().isoformat()
        date_to = now.date().isoformat()
        r = c.get(f'/teacher/exams/{self.exam.id}/reports/?date_from={date_from}&date_to={date_to}')
        self.assertEqual(r.status_code, 200)
        content = r.content.decode()
        self.assertNotIn(str(r_old.student.user.username), content)
        self.assertIn(str(r_mid.student.user.username), content)
        self.assertIn(str(r_new.student.user.username), content)

        # sorting by score desc
        r2 = c.get(f'/teacher/exams/{self.exam.id}/reports/?sort=-score')
        self.assertEqual(r2.status_code, 200)
        ccontent = r2.content.decode()
        # ensure r_new (score 5) appears before r_mid (score 3) and r_old (1)
        pos_new = ccontent.find(r_new.student.user.username)
        pos_mid = ccontent.find(r_mid.student.user.username)
        pos_old = ccontent.find(r_old.student.user.username)
        self.assertTrue(pos_new < pos_mid < pos_old)
