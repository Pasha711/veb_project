from decimal import Decimal

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import User

PASSWORD = 'Chai-12345'


def make_user(email='ivan@example.com', phone='0971234567', **kw):
    return User.objects.create_user(email=email, phone=phone, password=PASSWORD, **kw)


class AuthApiTests(APITestCase):
    def test_register_returns_tokens_and_bonus_account(self):
        resp = self.client.post(reverse('api-register'), {
            'email': 'Olha@Example.com', 'phone': '063 123 45 67', 'password': PASSWORD,
        })
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertIn('access', resp.data)
        self.assertEqual(resp.data['user']['email'], 'olha@example.com')
        self.assertEqual(resp.data['user']['role'], 'customer')
        self.assertEqual(resp.data['user']['bonus_account']['number'], '+380631234567')

    def test_register_cannot_set_admin_role(self):
        resp = self.client.post(reverse('api-register'), {
            'email': 'hacker@example.com', 'phone': '0631234567', 'password': PASSWORD, 'role': 'admin',
        })
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(User.objects.get(email='hacker@example.com').role, 'customer')

    def test_register_invalid_data(self):
        make_user()
        resp = self.client.post(reverse('api-register'), {
            'email': 'not-an-email', 'phone': '+380971234567', 'password': '123',
        })
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(set(resp.data), {'email', 'phone'})

    def test_register_weak_password(self):
        resp = self.client.post(reverse('api-register'), {
            'email': 'a@example.com', 'phone': '0501112233', 'password': '12345678',
        })
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('password', resp.data)

    def test_login_and_use_token(self):
        make_user()
        resp = self.client.post(reverse('api-token'), {'email': 'IVAN@example.com', 'password': PASSWORD})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + resp.data['access'])
        self.assertEqual(self.client.get(reverse('api-me')).data['email'], 'ivan@example.com')

    def test_login_wrong_password(self):
        make_user()
        resp = self.client.post(reverse('api-token'), {'email': 'ivan@example.com', 'password': 'wrong'})
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_blacklists_refresh(self):
        make_user()
        tokens = self.client.post(reverse('api-token'), {'email': 'ivan@example.com', 'password': PASSWORD}).data
        resp = self.client.post(reverse('api-logout'), {'refresh': tokens['refresh']})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        resp = self.client.post(reverse('api-token-refresh'), {'refresh': tokens['refresh']})
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)


class AccessTests(APITestCase):
    """401 без токена, 403 для ролі без прав."""

    def setUp(self):
        self.customer = make_user()
        self.admin = make_user('admin@example.com', '0500000000', role=User.Role.ADMIN)

    def test_no_token_401(self):
        for url in (reverse('api-me'), reverse('api-my-bonus'), reverse('user-list')):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_bad_token_401(self):
        self.client.credentials(HTTP_AUTHORIZATION='Bearer garbage')
        self.assertEqual(self.client.get(reverse('api-me')).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_customer_cannot_manage_users_403(self):
        self.client.force_authenticate(self.customer)
        self.assertEqual(self.client.get(reverse('user-list')).status_code, status.HTTP_403_FORBIDDEN)
        resp = self.client.patch(reverse('user-detail', args=[self.customer.pk]), {'role': 'admin'})
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.role, 'customer')

    def test_admin_can_list_and_change_role(self):
        self.client.force_authenticate(self.admin)
        resp = self.client.get(reverse('user-list'), {'search': '097'})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual([u['email'] for u in resp.data['results']], ['ivan@example.com'])
        resp = self.client.patch(reverse('user-detail', args=[self.customer.pk]), {'is_active': False})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.customer.refresh_from_db()
        self.assertFalse(self.customer.is_active)

    def test_admin_missing_user_404(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get(reverse('user-detail', args=[9999])).status_code, status.HTTP_404_NOT_FOUND)


class ProfileApiTests(APITestCase):
    def setUp(self):
        self.user = make_user()
        self.client.force_authenticate(self.user)

    def test_update_profile_moves_bonus_number(self):
        resp = self.client.patch(reverse('api-me'), {'last_name': 'Чайник', 'phone': '067-123-45-67'})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['bonus_account']['number'], '+380671234567')

    def test_cannot_change_own_role(self):
        self.client.patch(reverse('api-me'), {'role': 'admin'})
        self.user.refresh_from_db()
        self.assertEqual(self.user.role, 'customer')

    def test_update_taken_email(self):
        make_user('taken@example.com', '0500000000')
        resp = self.client.patch(reverse('api-me'), {'email': 'Taken@example.com'})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_bonus_balance(self):
        self.user.bonus_account.accrue(Decimal('500'))
        resp = self.client.get(reverse('api-my-bonus'))
        self.assertEqual(resp.data, {'number': '+380971234567', 'balance': '10.00'})

    def test_password_change(self):
        resp = self.client.post(reverse('api-password-change'), {'old_password': PASSWORD, 'new_password': 'Puer-2026!'})
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('Puer-2026!'))

    def test_password_change_wrong_old(self):
        resp = self.client.post(reverse('api-password-change'), {'old_password': 'nope', 'new_password': 'Puer-2026!'})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('old_password', resp.data)
