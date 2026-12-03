import logging

from django.conf import settings
from django.core.mail import send_mail

log = logging.getLogger(__name__)


def send_order_status_email(order):
    """Лист покупцю про статус замовлення. Помилка пошти не має ламати замовлення."""
    lines = [
        f'Вітаємо, {order.full_name}!',
        '',
        f'Статус вашого замовлення №{order.pk}: {order.get_status_display()}.',
        '',
    ]
    for item in order.items.all():
        lines.append(f'{item.tea_name} × {item.quantity} — {item.line_total} грн')
    lines.append(f'До сплати: {order.total} грн')
    if order.bonus_used:
        lines.append(f'Оплачено бонусами: {order.bonus_used} грн')
    if order.bonus_accrued:
        lines.append(f'На бонусний рахунок нараховано: {order.bonus_accrued} грн')
    lines += ['', 'T-Lab']

    try:
        send_mail(
            f'T-Lab: замовлення №{order.pk} — {order.get_status_display()}',
            '\n'.join(lines),
            settings.DEFAULT_FROM_EMAIL,
            [order.user.email],
        )
    except Exception:
        log.exception('Не вдалося надіслати лист про замовлення %s', order.pk)
