from django.http import JsonResponse
from rest_framework import viewsets, permissions
from rest_framework.response import Response
from .models import Course, Group, Question, Exam, Student, Teacher
from .serializers_api import CourseSerializer, GroupSerializer, QuestionSerializer, ExamSerializer
from .permissions import IsAdmin, IsTeacherOrAdmin


def health(request):
    return JsonResponse({'status': 'ok'})


class CourseViewSet(viewsets.ModelViewSet):
    queryset = Course.objects.all()
    serializer_class = CourseSerializer

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAdmin()]
        return [permissions.IsAuthenticated()]


class GroupViewSet(viewsets.ModelViewSet):
    queryset = Group.objects.all()
    serializer_class = GroupSerializer

    def get_permissions(self):
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAdmin()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        user = getattr(self.request, 'user', None)
        if user and hasattr(user, 'teacher_profile') and not user.is_staff:
            # Teacher sees only their groups
            return Group.objects.filter(teacher=user.teacher_profile)
        return super().get_queryset()


class QuestionViewSet(viewsets.ModelViewSet):
    queryset = Question.objects.all()
    serializer_class = QuestionSerializer

    def get_permissions(self):
        # teachers and admins can create/edit questions
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsTeacherOrAdmin()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        user = getattr(self.request, 'user', None)
        if user and hasattr(user, 'teacher_profile') and not user.is_staff:
            # teacher sees questions only for their courses
            return Question.objects.filter(course__groups__teacher=user.teacher_profile).distinct()
        return super().get_queryset()


class ExamViewSet(viewsets.ModelViewSet):
    queryset = Exam.objects.all()
    serializer_class = ExamSerializer

    def get_permissions(self):
        # creating/activating exams: admin only for MVP
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            return [IsAdmin()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        user = getattr(self.request, 'user', None)
        if user and hasattr(user, 'teacher_profile') and not user.is_staff:
            return Exam.objects.filter(group__teacher=user.teacher_profile)
        return super().get_queryset()


# Admin management for students and teachers
from .serializers_admin import (
    StudentSerializer, CreateStudentAdminSerializer,
    TeacherSerializer, CreateTeacherAdminSerializer,
)


class StudentViewSet(viewsets.ModelViewSet):
    queryset = Student.objects.select_related('user', 'group').all()

    def get_permissions(self):
        return [IsAdmin()]

    def list(self, request, *args, **kwargs):
        # simple filtering by group via ?group=<id>
        qs = self.get_queryset()
        group_id = request.query_params.get('group')
        if group_id:
            qs = qs.filter(group_id=group_id)
        page = self.paginate_queryset(qs)
        if page is not None:
            serializer = StudentSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = StudentSerializer(qs, many=True)
        return Response(serializer.data)

    def create(self, request, *args, **kwargs):
        serializer = CreateStudentAdminSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        obj = serializer.save()
        return Response({'id': obj.pk, 'username': obj.user.username}, status=201)


class TeacherViewSet(viewsets.ModelViewSet):
    queryset = Teacher.objects.select_related('user').all()

    def get_permissions(self):
        return [IsAdmin()]

    def list(self, request, *args, **kwargs):
        page = self.paginate_queryset(self.get_queryset())
        if page is not None:
            serializer = TeacherSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = TeacherSerializer(self.get_queryset(), many=True)
        return Response(serializer.data)

    def create(self, request, *args, **kwargs):
        serializer = CreateTeacherAdminSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        obj = serializer.save()
        return Response({'id': obj.pk, 'username': obj.user.username}, status=201)
