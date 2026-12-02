from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import UserCreationForm

from .models import User, normalize_phone, phone_validator


class PhoneCleanMixin:
    def clean_phone(self):
        phone = normalize_phone(self.cleaned_data['phone'])
        phone_validator(phone)
        qs = User.objects.filter(phone=phone)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError('Цей номер уже зареєстровано.')
        return phone


class SignUpForm(PhoneCleanMixin, UserCreationForm):
    class Meta:
        model = User
        fields = ('email', 'phone', 'first_name', 'last_name')
        help_texts = {'phone': 'Він же буде номером вашого бонусного рахунку.'}

    def clean_email(self):
        return self.cleaned_data['email'].lower()


class LoginForm(forms.Form):
    email = forms.EmailField(label='Email')
    password = forms.CharField(label='Пароль', widget=forms.PasswordInput)

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user = None
        super().__init__(*args, **kwargs)

    def clean(self):
        email = self.cleaned_data.get('email')
        password = self.cleaned_data.get('password')
        if email and password:
            self.user = authenticate(self.request, email=email.lower(), password=password)
            if self.user is None:
                raise forms.ValidationError('Невірний email або пароль.')
        return self.cleaned_data


class ProfileForm(PhoneCleanMixin, forms.ModelForm):
    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email', 'phone')

    def clean_email(self):
        email = self.cleaned_data['email'].lower()
        if User.objects.filter(email=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('Цей email уже використовується.')
        return email
