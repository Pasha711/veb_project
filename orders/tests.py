from decimal import Decimal
from unittest import mock

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from catalog.models import Origin, Tea
from orders.models import CartItem, Order
from users.models import User

ADDRESS = {'city': 'Київ', 'address': 'НП №12'}


def make_user(email='ivan@example.com', phone='0971234567', **kw):
    return User.objects.create_user(email=email, phone=phone, password='Chai-12345',
                                    first_name='Іван', last_name='Чайник', **kw)


class BaseOrderTest(APITestCase):
    def setUp(self):
        self.user = make_user()
        self.admin = make_user('admin@example.com', '0500000000', role=User.Role.ADMIN)
        self.oolong = Tea.objects.create(name='Milk Oolong', tea_type='oolong', origin=Origin.objects.create(country='Taiwan'), processing='rolled', fermentation='light', price='150.00')
        self.sencha = Tea.objects.create(name='Sencha', tea_type='green', origin=Origin.objects.create(country='Japan'), processing='steamed', fermentation='none', price='100.00')
        self.client.force_authenticate(self.user)
        patcher = mock.patch('orders.notifications.send_mail')
        self.send_mail = patcher.start()
        self.addCleanup(patcher.stop)

    def fill_cart(self):
        CartItem.objects.create(user=self.user, tea=self.oolong, quantity=2)  # 300
        CartItem.objects.create(user=self.user, tea=self.sencha, quantity=1)  # 100

    def checkout(self, **extra):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(reverse('order-list'), {**ADDRESS, **extra})

    def set_status(self, order_id, new_status):
        self.client.force_authenticate(self.admin)
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.patch(reverse('order-status', args=[order_id]), {'status': new_status})


class CartTests(BaseOrderTest):
    def test_add_same_tea_twice_sums_quantity(self):
        self.client.post(reverse('cart-list'), {'tea': self.oolong.pk, 'quantity': 2})
        resp = self.client.post(reverse('cart-list'), {'tea': self.oolong.pk, 'quantity': 3})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['quantity'], 5)
        self.assertEqual(resp.data['line_total'], '750.00')

    def test_add_invalid(self):
        resp = self.client.post(reverse('cart-list'), {'tea': 9999, 'quantity': 0})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(set(resp.data), {'tea', 'quantity'})

    def test_cart_is_private(self):
        item = CartItem.objects.create(user=self.admin, tea=self.oolong)
        resp = self.client.patch(reverse('cart-detail', args=[item.pk]), {'quantity': 9})
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_cart_without_token_401(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(reverse('cart-list')).status_code, status.HTTP_401_UNAUTHORIZED)


class CheckoutTests(BaseOrderTest):
    def test_checkout_from_cart(self):
        self.fill_cart()
        resp = self.checkout()
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data['total'], '400.00')
        self.assertEqual(resp.data['full_name'], 'Іван Чайник')  # з профілю
        self.assertEqual(resp.data['phone'], '+380971234567')
        self.assertEqual(len(resp.data['items']), 2)
        self.assertFalse(CartItem.objects.filter(user=self.user).exists())
        self.send_mail.assert_called_once()
        self.assertEqual(self.send_mail.call_args.args[3], ['ivan@example.com'])

    def test_price_change_does_not_touch_history(self):
        self.fill_cart()
        order_id = self.checkout().data['id']
        self.oolong.price = Decimal('999')
        self.oolong.save()
        resp = self.client.get(reverse('order-detail', args=[order_id]))
        self.assertEqual(resp.data['items'][0]['price'], '150.00')

    def test_empty_cart(self):
        resp = self.checkout()
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Order.objects.exists())
        self.send_mail.assert_not_called()

    def test_pay_with_bonuses_up_to_ten_percent(self):
        self.user.bonus_account.refund(Decimal('100'))  # поклали 100 бонусів
        self.fill_cart()
        resp = self.checkout(bonus_to_spend='40')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data['total'], '360.00')
        self.user.bonus_account.refresh_from_db()
        self.assertEqual(self.user.bonus_account.balance, Decimal('60.00'))

    def test_too_many_bonuses(self):
        self.user.bonus_account.refund(Decimal('100'))
        self.fill_cart()
        resp = self.checkout(bonus_to_spend='41')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(CartItem.objects.filter(user=self.user).exists())  # кошик не зачепили
        self.user.bonus_account.refresh_from_db()
        self.assertEqual(self.user.bonus_account.balance, Decimal('100.00'))

    def test_bonuses_more_than_balance(self):
        self.fill_cart()
        resp = self.checkout(bonus_to_spend='10')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_mail_failure_does_not_break_order(self):
        self.send_mail.side_effect = ConnectionError('smtp down')
        self.fill_cart()
        with self.assertLogs('orders.notifications', 'ERROR'):
            resp = self.checkout()
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)


class OrderAccessAndStatusTests(BaseOrderTest):
    def setUp(self):
        super().setUp()
        self.fill_cart()
        self.order_id = self.checkout().data['id']
        self.send_mail.reset_mock()

    def test_customer_sees_only_own_orders(self):
        other = make_user('olha@example.com', '0631234567')
        self.client.force_authenticate(other)
        self.assertEqual(self.client.get(reverse('order-list')).data['count'], 0)
        resp = self.client.get(reverse('order-detail', args=[self.order_id]))
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_admin_sees_all_orders(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get(reverse('order-list')).data['count'], 1)

    def test_orders_without_token_401(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(reverse('order-list')).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_customer_cannot_change_status_403(self):
        resp = self.client.patch(reverse('order-status', args=[self.order_id]), {'status': 'delivered'})
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Order.objects.get(pk=self.order_id).status, 'new')

    def test_full_flow_accrues_two_percent_and_emails(self):
        for s in ('confirmed', 'shipped', 'delivered'):
            resp = self.set_status(self.order_id, s)
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['bonus_accrued'], '8.00')  # 2% від 400
        self.user.bonus_account.refresh_from_db()
        self.assertEqual(self.user.bonus_account.balance, Decimal('8.00'))
        self.assertEqual(self.send_mail.call_count, 3)
        self.assertIn('доставлене', self.send_mail.call_args.args[0])

    def test_wrong_transition(self):
        resp = self.set_status(self.order_id, 'delivered')  # з «нове» одразу в «доставлене» не можна
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.send_mail.assert_not_called()

    def test_missing_order_404(self):
        self.assertEqual(self.set_status(9999, 'confirmed').status_code, status.HTTP_404_NOT_FOUND)

    def test_customer_cancels_new_order_and_gets_bonuses_back(self):
        Order.objects.filter(pk=self.order_id).update(bonus_used=Decimal('15'))
        with self.captureOnCommitCallbacks(execute=True):
            resp = self.client.post(reverse('order-cancel', args=[self.order_id]))
        self.assertEqual(resp.data['status'], 'cancelled')
        self.user.bonus_account.refresh_from_db()
        self.assertEqual(self.user.bonus_account.balance, Decimal('15.00'))
        self.send_mail.assert_called_once()

    def test_customer_cannot_cancel_shipped(self):
        self.set_status(self.order_id, 'confirmed')
        self.set_status(self.order_id, 'shipped')
        self.client.force_authenticate(self.user)
        resp = self.client.post(reverse('order-cancel', args=[self.order_id]))
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
