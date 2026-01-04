from django.contrib import admin
from .models import Direction, Course, Teacher, Group, Student, Question, Choice, Exam, ExamAttempt, Answer

admin.site.register(Direction)
admin.site.register(Course)
admin.site.register(Teacher)
admin.site.register(Group)
admin.site.register(Student)
admin.site.register(Question)
admin.site.register(Choice)
admin.site.register(Exam)
admin.site.register(ExamAttempt)
admin.site.register(Answer)
