"""Бізнес-логіка замовлень: оформлення з кошика, зміна статусу, бонуси, листи."""
from decimal import Decimal

from django.db import transaction

from users.models import BonusAccount

from .models import CartItem, Order, OrderItem
from .notifications import send_order_status_email


class OrderError(Exception):
    pass


def _notify(order):
    transaction.on_commit(lambda: send_order_status_email(order))


@transaction.atomic
def checkout(user, *, full_name, phone, city, address, comment='', bonus_to_spend=Decimal('0')):
    cart = list(CartItem.objects.filter(user=user).select_related('tea').select_for_update())
    if not cart:
        raise OrderError('Кошик порожній.')

    subtotal = sum((item.line_total for item in cart), Decimal('0'))
    account = BonusAccount.objects.get(user=user)
    if bonus_to_spend:
        limit = account.max_spend_for(subtotal)
        if bonus_to_spend > limit:
            raise OrderError(f'Бонусами можна оплатити не більше {limit} грн.')
        account.spend(bonus_to_spend, subtotal)

    order = Order.objects.create(
        user=user,
        full_name=full_name, phone=phone, city=city, address=address, comment=comment,
        subtotal=subtotal, bonus_used=bonus_to_spend, total=subtotal - bonus_to_spend,
    )
    OrderItem.objects.bulk_create([
        OrderItem(order=order, tea=item.tea, tea_name=item.tea.name, price=item.tea.price, quantity=item.quantity)
        for item in cart
    ])
    CartItem.objects.filter(user=user).delete()
    _notify(order)
    return order


@transaction.atomic
def change_status(order, new_status):
    order = Order.objects.select_for_update().get(pk=order.pk)
    if not order.can_change_to(new_status):
        raise OrderError(
            f'Не можна змінити статус з «{order.get_status_display()}» на «{Order.Status(new_status).label}».'
        )
    account = BonusAccount.objects.get(user_id=order.user_id)
    if new_status == Order.Status.CANCELLED and order.bonus_used:
        account.refund(order.bonus_used)
    if new_status == Order.Status.DELIVERED:
        # 2% нараховуємо, коли покупку завершено, від суми, сплаченої грошима
        order.bonus_accrued = account.accrue(order.total)

    order.status = new_status
    order.save(update_fields=['status', 'bonus_accrued', 'updated_at'])
    _notify(order)
    return order
