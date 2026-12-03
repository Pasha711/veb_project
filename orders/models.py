from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from catalog.models import Tea

MAX_QUANTITY = 50


class CartItem(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='cart_items')
    tea = models.ForeignKey(Tea, on_delete=models.CASCADE)
    quantity = models.PositiveSmallIntegerField(
        default=1, validators=[MinValueValidator(1), MaxValueValidator(MAX_QUANTITY)],
    )
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'tea'], name='unique_tea_in_cart')]
        ordering = ['added_at']

    @property
    def line_total(self):
        return self.tea.price * self.quantity


class Order(models.Model):
    class Status(models.TextChoices):
        NEW = 'new', 'нове'
        CONFIRMED = 'confirmed', 'підтверджене'
        SHIPPED = 'shipped', 'відправлене'
        DELIVERED = 'delivered', 'доставлене'
        CANCELLED = 'cancelled', 'скасоване'

    # з якого статусу в який можна перейти
    TRANSITIONS = {
        Status.NEW: {Status.CONFIRMED, Status.CANCELLED},
        Status.CONFIRMED: {Status.SHIPPED, Status.CANCELLED},
        Status.SHIPPED: {Status.DELIVERED},
        Status.DELIVERED: set(),
        Status.CANCELLED: set(),
    }

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='orders')
    status = models.CharField('статус', max_length=16, choices=Status.choices, default=Status.NEW)

    full_name = models.CharField('отримувач', max_length=150)
    phone = models.CharField('телефон', max_length=13)
    city = models.CharField('місто', max_length=100)
    address = models.CharField('адреса / відділення', max_length=255)
    comment = models.TextField('коментар', blank=True)

    subtotal = models.DecimalField('сума товарів', max_digits=10, decimal_places=2)
    bonus_used = models.DecimalField('оплачено бонусами', max_digits=10, decimal_places=2, default=Decimal('0'))
    total = models.DecimalField('до сплати', max_digits=10, decimal_places=2)
    bonus_accrued = models.DecimalField('нараховано бонусів', max_digits=10, decimal_places=2, default=Decimal('0'))

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'замовлення'
        verbose_name_plural = 'замовлення'

    def __str__(self):
        return f'Замовлення №{self.pk}'

    def can_change_to(self, status):
        return status in self.TRANSITIONS[self.status]


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    tea = models.ForeignKey(Tea, on_delete=models.SET_NULL, null=True)
    # назва й ціна на момент покупки, щоб історія не змінювалась разом із каталогом
    tea_name = models.CharField(max_length=120)
    price = models.DecimalField(max_digits=8, decimal_places=2)
    quantity = models.PositiveSmallIntegerField()

    @property
    def line_total(self):
        return self.price * self.quantity
