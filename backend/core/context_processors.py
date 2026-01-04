def role_flags(request):
    user = getattr(request, 'user', None)
    is_teacher = False
    is_student = False
    if user and user.is_authenticated:
        try:
            is_teacher = hasattr(user, 'teacher_profile')
        except Exception:
            is_teacher = False
        try:
            is_student = hasattr(user, 'student_profile')
        except Exception:
            is_student = False
    return {
        'is_teacher': is_teacher,
        'is_student': is_student,
    }
