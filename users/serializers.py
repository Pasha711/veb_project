from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import BonusAccount, User, normalize_phone, phone_validator


def clean_phone(value, instance=None):
    phone = normalize_phone(value)
    try:
        phone_validator(phone)
    except DjangoValidationError as e:
        raise serializers.ValidationError(e.messages)
    qs = User.objects.filter(phone=phone)
    if instance is not None:
        qs = qs.exclude(pk=instance.pk)
    if qs.exists():
        raise serializers.ValidationError('Цей номер уже зареєстровано.')
    return phone


def clean_email(value, instance=None):
    email = value.lower()
    qs = User.objects.filter(email=email)
    if instance is not None:
        qs = qs.exclude(pk=instance.pk)
    if qs.exists():
        raise serializers.ValidationError('Цей email уже використовується.')
    return email


class BonusAccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = BonusAccount
        fields = ('number', 'balance')
        read_only_fields = fields


class UserSerializer(serializers.ModelSerializer):
    """Свій профіль: роль і бонуси видно, але змінити їх не можна."""
    # оголошені явно, щоб спершу нормалізувати значення, а потім перевіряти унікальність
    email = serializers.EmailField()
    phone = serializers.CharField(max_length=20)
    bonus_account = BonusAccountSerializer(read_only=True)

    class Meta:
        model = User
        fields = ('id', 'email', 'phone', 'first_name', 'last_name', 'role', 'bonus_account', 'date_joined')
        read_only_fields = ('id', 'role', 'date_joined')

    def validate_email(self, value):
        return clean_email(value, self.instance)

    def validate_phone(self, value):
        return clean_phone(value, self.instance)


class AdminUserSerializer(UserSerializer):
    """Для адміністратора: може змінити роль і заблокувати користувача."""

    class Meta(UserSerializer.Meta):
        fields = UserSerializer.Meta.fields + ('is_active',)
        read_only_fields = ('id', 'date_joined')


class RegisterSerializer(UserSerializer):
    password = serializers.CharField(write_only=True, style={'input_type': 'password'})

    class Meta(UserSerializer.Meta):
        fields = ('id', 'email', 'phone', 'first_name', 'last_name', 'password', 'role', 'bonus_account')

    def validate(self, attrs):
        user = User(**{k: v for k, v in attrs.items() if k != 'password'})
        try:
            validate_password(attrs['password'], user)
        except DjangoValidationError as e:
            raise serializers.ValidationError({'password': e.messages})
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class PasswordChangeSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)

    def validate_old_password(self, value):
        if not self.context['request'].user.check_password(value):
            raise serializers.ValidationError('Невірний поточний пароль.')
        return value

    def validate_new_password(self, value):
        try:
            validate_password(value, self.context['request'].user)
        except DjangoValidationError as e:
            raise serializers.ValidationError(e.messages)
        return value


class EmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        attrs[self.username_field] = attrs[self.username_field].lower()
        data = super().validate(attrs)
        data['role'] = self.user.role
        return data
