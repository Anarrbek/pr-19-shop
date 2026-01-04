from rest_framework.permissions import BasePermission


class IsAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_staff)


class IsTeacher(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and hasattr(request.user, 'teacher_profile'))


class IsStudent(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and hasattr(request.user, 'student_profile'))


class IsTeacherOrAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(IsAdmin().has_permission(request, view) or IsTeacher().has_permission(request, view))
