from django.conf import settings
from django.db import models
from django.contrib.auth.models import User


class Direction(models.Model):
    name = models.CharField(max_length=128)

    def __str__(self):
        return self.name


class Course(models.Model):
    title = models.CharField(max_length=200)
    direction = models.ForeignKey(Direction, on_delete=models.CASCADE, related_name='courses')

    def __str__(self):
        return f"{self.title} ({self.direction})"


class Teacher(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='teacher_profile')
    bio = models.TextField(blank=True)

    def __str__(self):
        return self.user.get_full_name() or self.user.username


class Group(models.Model):
    name = models.CharField(max_length=64)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='groups')
    teacher = models.ForeignKey(Teacher, on_delete=models.SET_NULL, null=True, blank=True, related_name='groups')

    def __str__(self):
        return self.name


class Student(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='student_profile')
    group = models.ForeignKey(Group, on_delete=models.SET_NULL, null=True, blank=True, related_name='students')

    def __str__(self):
        return self.user.get_full_name() or self.user.username


class Question(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='questions')
    text = models.TextField()

    def __str__(self):
        return f"Q#{self.pk} {self.text[:80]}"


class Choice(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='choices')
    text = models.CharField(max_length=500)
    is_correct = models.BooleanField(default=False)

    def __str__(self):
        return self.text


class Exam(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='exams')
    # support multiple groups per exam; keep existing group for compatibility
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='exams')
    groups = models.ManyToManyField(Group, related_name='exams_m2m', blank=True)

    title = models.CharField(max_length=200, blank=True)
    questions_count = models.PositiveSmallIntegerField(default=30)
    duration_minutes = models.PositiveSmallIntegerField(default=30)
    opens_at = models.DateTimeField(null=True, blank=True)
    closes_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=False)

    # report release: when True, students receive generated reports and can see correct answers/score
    report_released = models.BooleanField(default=False)
    report_released_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.title or f"Exam {self.pk} ({self.course})"


class ExamAttempt(models.Model):
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name='attempts')
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='attempts')
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    score = models.IntegerField(null=True, blank=True)
    completed = models.BooleanField(default=False)

    # store randomized per-student ordering
    questions_order = models.JSONField(null=True, blank=True)
    choices_order = models.JSONField(null=True, blank=True)

    class Meta:
        unique_together = ('exam', 'student')

    def total_possible(self):
        return len(self.questions_order or [])

    def time_remaining_seconds(self):
        if not self.started_at:
            return None
        from django.utils import timezone
        import datetime
        deadline = self.started_at + datetime.timedelta(minutes=self.exam.duration_minutes)
        remaining = (deadline - timezone.now())
        return max(int(remaining.total_seconds()), 0)

    def has_timed_out(self):
        from django.utils import timezone
        import datetime
        if not self.started_at:
            return False
        deadline = self.started_at + datetime.timedelta(minutes=self.exam.duration_minutes)
        return timezone.now() > deadline

    def finalize_if_needed(self):
        if self.completed:
            return
        if self.has_timed_out():
            # mark finished and calculate score based on answers so far
            from django.utils import timezone
            import datetime
            self.finished_at = self.started_at + datetime.timedelta(minutes=self.exam.duration_minutes)
            self.calculate_score()
            self.completed = True
            self.save()

        # After finalizing, attempt to trigger exam report release check (async friendly)
        try:
            from .tasks import check_and_release_report
            check_and_release_report.delay(self.exam.id)
        except Exception:
            # ignore import/time issues when running in test/without celery; tests may call task synchronously
            pass

    def calculate_score(self):
        answers = self.answers.select_related('choice')
        correct = sum(1 for a in answers if a.choice and a.choice.is_correct)
        incorrect = sum(1 for a in answers if a.choice and not a.choice.is_correct)
        self.score = correct
        self.save()
        return {'score': self.score, 'correct': correct, 'incorrect': incorrect}


class Answer(models.Model):
    attempt = models.ForeignKey(ExamAttempt, on_delete=models.CASCADE, related_name='answers')
    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    choice = models.ForeignKey(Choice, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        unique_together = ('attempt', 'question')

    def __str__(self):
        return f"Answer by {self.attempt.student} on Q{self.question.pk}"


class StudentExamReport(models.Model):
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name='reports')
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='exam_reports')
    correct = models.IntegerField()
    incorrect = models.IntegerField()
    score = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('exam', 'student')

    def __str__(self):
        return f"Report: exam {self.exam.pk} student {self.student.user.username} -> {self.score}"
