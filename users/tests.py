from decimal import Decimal

from django.core import mail
from django.test import TestCase
from django.urls import reverse

from .models import BonusAccount, User


def make_user(**kw):
    data = {'email': 'ivan@example.com', 'phone': '097 123 45 67', 'password': 'Chai-12345'}
    data.update(kw)
    return User.objects.create_user(**data)


class BonusAccountTests(TestCase):
    def test_account_created_with_phone_number(self):
        user = make_user()
        self.assertEqual(user.phone, '+380971234567')
        self.assertEqual(user.bonus_account.number, '+380971234567')
        self.assertEqual(user.bonus_account.balance, 0)

    def test_number_follows_phone(self):
        user = make_user()
        user.phone = '0501112233'
        user.save()
        self.assertEqual(BonusAccount.objects.get(user=user).number, '+380501112233')

    def test_accrue_two_percent(self):
        acc = make_user().bonus_account
        self.assertEqual(acc.accrue(Decimal('1250')), Decimal('25.00'))
        acc.refresh_from_db()
        self.assertEqual(acc.balance, Decimal('25.00'))

    def test_spend_limited_to_ten_percent(self):
        acc = make_user().bonus_account
        acc.balance = Decimal('100')
        acc.save()
        self.assertEqual(acc.max_spend_for(300), Decimal('30.00'))
        with self.assertRaises(ValueError):
            acc.spend(31, 300)
        acc.spend(30, 300)
        acc.refresh_from_db()
        self.assertEqual(acc.balance, Decimal('70.00'))


class AuthViewsTests(TestCase):
    def test_signup_logs_in(self):
        resp = self.client.post(reverse('users:signup'), {
            'email': 'Olha@Example.com', 'phone': '+380631234567',
            'first_name': 'Ольга', 'last_name': '',
            'password1': 'Chai-12345', 'password2': 'Chai-12345',
        })
        self.assertRedirects(resp, reverse('users:profile'))
        user = User.objects.get(email='olha@example.com')
        self.assertTrue(BonusAccount.objects.filter(user=user, number='+380631234567').exists())
        self.assertContains(self.client.get(reverse('users:profile')), '+380631234567')

    def test_signup_requires_email_and_phone(self):
        resp = self.client.post(reverse('users:signup'), {
            'email': '', 'phone': '', 'password1': 'Chai-12345', 'password2': 'Chai-12345',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertIn('email', resp.context['form'].errors)
        self.assertIn('phone', resp.context['form'].errors)

    def test_duplicate_phone_in_other_format(self):
        make_user()
        resp = self.client.post(reverse('users:signup'), {
            'email': 'other@example.com', 'phone': '380971234567',
            'password1': 'Chai-12345', 'password2': 'Chai-12345',
        })
        self.assertIn('phone', resp.context['form'].errors)

    def test_login_logout(self):
        make_user()
        resp = self.client.post(reverse('users:login'), {'email': 'IVAN@example.com', 'password': 'Chai-12345'})
        self.assertRedirects(resp, reverse('users:profile'))
        resp = self.client.post(reverse('users:logout'))
        self.assertRedirects(resp, reverse('users:login'))
        self.assertEqual(self.client.get(reverse('users:profile')).status_code, 302)

    def test_login_wrong_password(self):
        make_user()
        resp = self.client.post(reverse('users:login'), {'email': 'ivan@example.com', 'password': 'nope'})
        self.assertContains(resp, 'Невірний email або пароль')

    def test_login_ignores_external_next(self):
        make_user()
        resp = self.client.post(reverse('users:login'), {
            'email': 'ivan@example.com', 'password': 'Chai-12345', 'next': 'https://evil.example/',
        })
        self.assertRedirects(resp, reverse('users:profile'))

    def test_profile_requires_login(self):
        resp = self.client.get(reverse('users:profile'))
        self.assertRedirects(resp, reverse('users:login') + '?next=' + reverse('users:profile'))

    def test_edit_profile(self):
        user = make_user()
        self.client.force_login(user)
        resp = self.client.post(reverse('users:profile_edit'), {
            'first_name': 'Іван', 'last_name': 'Чайник', 'email': 'ivan@example.com', 'phone': '0671234567',
        })
        self.assertRedirects(resp, reverse('users:profile'))
        user.refresh_from_db()
        self.assertEqual(user.last_name, 'Чайник')
        self.assertEqual(user.bonus_account.number, '+380671234567')

    def test_password_reset_sends_email(self):
        make_user()
        self.client.post(reverse('users:password_reset'), {'email': 'ivan@example.com'})
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('/account/password/reset/', mail.outbox[0].body)
