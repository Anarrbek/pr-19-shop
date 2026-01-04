from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.permissions import IsAdminUser
from .serializers import CreateStudentSerializer, CreateTeacherSerializer


class CreateStudentView(generics.CreateAPIView):
    permission_classes = (IsAdminUser,)
    serializer_class = CreateStudentSerializer


class CreateTeacherView(generics.CreateAPIView):
    permission_classes = (IsAdminUser,)
    serializer_class = CreateTeacherSerializer


class PingView(generics.GenericAPIView):
    permission_classes = ()

    def get(self, request):
        return Response({'ping': 'ok'})
