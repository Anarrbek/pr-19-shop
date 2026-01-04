from django.urls import path
from django.views.generic import TemplateView
from .views import health
from .views_auth import CreateStudentView, CreateTeacherView, PingView
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)

# UI views
from .views_ui import LoginView, LogoutView, StudentRegisterView, exams_ui, attempt_detail, leaderboard_view, teacher_dashboard, index_view, teacher_exam_reports, teacher_exam_reports_csv, teacher_release_reports, demo_reports

from .api_views import exam_report

from rest_framework.routers import DefaultRouter
from .views import CourseViewSet, GroupViewSet, QuestionViewSet, ExamViewSet, StudentViewSet, TeacherViewSet

router = DefaultRouter()
router.register(r'courses', CourseViewSet, basename='course')
router.register(r'groups', GroupViewSet, basename='group')
router.register(r'questions', QuestionViewSet, basename='question')
# replace default exam viewset with extended one that supports start action
from .views_exams import ExamViewSetWithActions
router.register(r'exams', ExamViewSetWithActions, basename='exam')

# Admin management
router.register(r'students', StudentViewSet, basename='student')
router.register(r'teachers', TeacherViewSet, basename='teacher')

# Attempts endpoints (submit answers)
from .views_attempts import AttemptViewSet
router.register(r'attempts', AttemptViewSet, basename='attempt')

urlpatterns = [
    # Root main screen (redirects authenticated users)
    path('', index_view, name='index'),

    path('health/', health, name='health'),
    path('ping/', PingView.as_view(), name='ping'),

    # UI pages
    path('login/', LoginView.as_view(), name='login'),
    # legacy Django default login path — redirect/use our login view to avoid 404s
    path('accounts/login/', LoginView.as_view(), name='accounts_login'),
    path('register/student/', StudentRegisterView.as_view(), name='register_student'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('exams-ui/', exams_ui, name='exams_ui'),
    path('attempts/<int:pk>/', attempt_detail, name='attempt_detail'),
    path('leaderboard/', leaderboard_view, name='leaderboard'),
    path('teacher/', teacher_dashboard, name='teacher_dashboard'),
    path('teacher/exams/<int:exam_id>/reports/', teacher_exam_reports, name='teacher_exam_reports'),
    path('teacher/exams/<int:exam_id>/reports/csv/', teacher_exam_reports_csv, name='teacher_exam_reports_csv'),
    path('teacher/exams/<int:exam_id>/release/', teacher_release_reports, name='teacher_exam_release'),

    # public demo reports (anonymized sample data visible to all)
    path('reports/demo/', demo_reports, name='reports_demo'),

    # JWT
    path('api/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),

    # reports API
    path('api/exams/<int:pk>/report/', exam_report, name='api_exam_report'),

    # Admin-only user creation (API paths avoid clashing with Django admin site)
    path('admin-api/create-student/', CreateStudentView.as_view(), name='create_student'),
    path('admin-api/create-teacher/', CreateTeacherView.as_view(), name='create_teacher'),
]

urlpatterns += router.urls
