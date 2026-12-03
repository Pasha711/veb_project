from unittest import mock

from django.test import TestCase, override_settings

from catalog.models import Origin, Tea
from orders.models import Order, OrderItem
from orders.notifications import send_order_status_email
from users.models import User

SMTP_MAILERS = {
    'default': {
        'BACKEND': 'django.core.mail.backends.smtp.EmailBackend',
        'OPTIONS': {'host': 'mailpit', 'port': 1025},
    },
}


@override_settings(MAILERS=SMTP_MAILERS)
class SmtpMailTests(TestCase):
    """Лист іде через SMTP (у Docker це Mailpit). Справжнє з'єднання замінено моком."""

    def setUp(self):
        user = User.objects.create_user(email='ivan@example.com', phone='0971234567', password='Chai-12345')
        tea = Tea.objects.create(
            name='Sencha', tea_type='green', origin=Origin.objects.create(country='Japan'),
            processing='steamed', fermentation='none', price='100.00',
        )
        self.order = Order.objects.create(
            user=user, full_name='Іван', phone=user.phone, city='Київ', address='НП №1',
            subtotal='200.00', total='200.00',
        )
        OrderItem.objects.create(order=self.order, tea=tea, tea_name=tea.name, price=tea.price, quantity=2)

    @mock.patch('smtplib.SMTP')
    def test_status_email_sent_via_smtp(self, smtp_cls):
        send_order_status_email(self.order)

        smtp_cls.assert_called_once()
        self.assertEqual(smtp_cls.call_args.args[:2], ('mailpit', 1025))
        conn = smtp_cls.return_value
        conn.sendmail.assert_called_once()
        from_addr, to_addrs, raw = conn.sendmail.call_args.args
        self.assertEqual(to_addrs, ['ivan@example.com'])
        self.assertIn(b'Sencha', raw)

    @mock.patch('smtplib.SMTP', side_effect=ConnectionRefusedError)
    def test_smtp_down_is_logged_not_raised(self, smtp_cls):
        with self.assertLogs('orders.notifications', 'ERROR') as logs:
            send_order_status_email(self.order)
        self.assertIn(f'замовлення {self.order.pk}', logs.output[0])
