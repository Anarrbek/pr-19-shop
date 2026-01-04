from rest_framework import serializers
from django.contrib.auth.models import User
from .models import Student, Teacher, Group


class SimpleUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'username', 'first_name', 'last_name', 'email')


class StudentSerializer(serializers.ModelSerializer):
    user = SimpleUserSerializer()
    group = serializers.PrimaryKeyRelatedField(queryset=Group.objects.all())

    class Meta:
        model = Student
        fields = ('id', 'user', 'group')


class CreateStudentAdminSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True)
    first_name = serializers.CharField(required=False)
    last_name = serializers.CharField(required=False)
    email = serializers.EmailField(required=False)
    group = serializers.IntegerField(required=False)

    def create(self, validated_data):
        user = User.objects.create_user(
            username=validated_data['username'],
            password=validated_data['password'],
            first_name=validated_data.get('first_name', ''),
            last_name=validated_data.get('last_name', ''),
            email=validated_data.get('email', ''),
        )
        student = Student.objects.create(user=user, group_id=validated_data.get('group'))
        return student


class TeacherSerializer(serializers.ModelSerializer):
    user = SimpleUserSerializer()

    class Meta:
        model = Teacher
        fields = ('id', 'user')


class CreateTeacherAdminSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True)
    first_name = serializers.CharField(required=False)
    last_name = serializers.CharField(required=False)
    email = serializers.EmailField(required=False)

    def create(self, validated_data):
        user = User.objects.create_user(
            username=validated_data['username'],
            password=validated_data['password'],
            first_name=validated_data.get('first_name', ''),
            last_name=validated_data.get('last_name', ''),
            email=validated_data.get('email', ''),
            is_staff=False,
        )
        teacher = Teacher.objects.create(user=user)
        return teacher
