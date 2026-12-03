from decimal import Decimal, ROUND_DOWN

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import RegexValidator
from django.db import models, transaction

phone_validator = RegexValidator(
    r'^\+380\d{9}$',
    'Номер телефону має бути у форматі +380XXXXXXXXX.',
)


def normalize_phone(raw):
    """Зводить '097 123-45-67', '0971234567', '380971234567' до '+380971234567'."""
    digits = ''.join(ch for ch in str(raw) if ch.isdigit())
    if len(digits) == 10 and digits.startswith('0'):
        digits = '38' + digits
    return '+' + digits if digits else ''


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, phone, password, **extra):
        if not email:
            raise ValueError('Email обовʼязковий')
        if not phone:
            raise ValueError('Телефон обовʼязковий')
        user = self.model(
            email=self.normalize_email(email),
            phone=normalize_phone(phone),
            **extra,
        )
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, phone, password=None, **extra):
        extra.setdefault('is_staff', False)
        extra.setdefault('is_superuser', False)
        return self._create_user(email, phone, password, **extra)

    def create_superuser(self, email, phone, password=None, **extra):
        extra['is_staff'] = True
        extra['is_superuser'] = True
        extra['role'] = User.Role.ADMIN
        return self._create_user(email, phone, password, **extra)


class User(AbstractUser):
    class Role(models.TextChoices):
        CUSTOMER = 'customer', 'покупець'
        ADMIN = 'admin', 'адміністратор'

    # Логін по email, username не потрібен
    username = None
    email = models.EmailField('email', unique=True)
    phone = models.CharField('телефон', max_length=13, unique=True, validators=[phone_validator])
    role = models.CharField('роль', max_length=16, choices=Role.choices, default=Role.CUSTOMER)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['phone']

    objects = UserManager()

    class Meta:
        verbose_name = 'користувач'
        verbose_name_plural = 'користувачі'

    def __str__(self):
        return self.get_full_name() or self.email

    @property
    def is_admin(self):
        return self.role == self.Role.ADMIN or self.is_superuser

    def save(self, *args, **kwargs):
        self.phone = normalize_phone(self.phone)
        creating = self._state.adding
        super().save(*args, **kwargs)
        if creating:
            BonusAccount.objects.create(user=self, number=self.phone)
        else:
            # номер рахунку завжди дорівнює телефону
            BonusAccount.objects.filter(user=self).exclude(number=self.phone).update(number=self.phone)
            cached = self._state.fields_cache.get('bonus_account')
            if cached is not None:
                cached.number = self.phone


class BonusAccount(models.Model):
    ACCRUAL_RATE = Decimal('0.02')    # 2% від суми покупки
    MAX_SPEND_RATE = Decimal('0.10')  # бонусами можна оплатити до 10% суми

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='bonus_account')
    number = models.CharField('номер рахунку', max_length=13, unique=True)
    balance = models.DecimalField('баланс', max_digits=10, decimal_places=2, default=Decimal('0'))
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'бонусний рахунок'
        verbose_name_plural = 'бонусні рахунки'

    def __str__(self):
        return f'{self.number}: {self.balance}'

    @staticmethod
    def _money(value):
        return Decimal(value).quantize(Decimal('0.01'), rounding=ROUND_DOWN)

    def max_spend_for(self, order_total):
        """Скільки бонусів можна списати на замовлення з такою сумою."""
        return min(self.balance, self._money(Decimal(order_total) * self.MAX_SPEND_RATE))

    @transaction.atomic
    def spend(self, amount, order_total):
        amount = self._money(amount)
        acc = BonusAccount.objects.select_for_update().get(pk=self.pk)
        if amount < 0 or amount > acc.max_spend_for(order_total):
            raise ValueError('Не можна списати стільки бонусів')
        acc.balance -= amount
        acc.save(update_fields=['balance'])
        self.balance = acc.balance
        return amount

    @transaction.atomic
    def refund(self, amount):
        """Повертає списані бонуси (наприклад, коли замовлення скасовано)."""
        amount = self._money(amount)
        acc = BonusAccount.objects.select_for_update().get(pk=self.pk)
        acc.balance += amount
        acc.save(update_fields=['balance'])
        self.balance = acc.balance
        return amount

    @transaction.atomic
    def accrue(self, purchase_total):
        """Нараховує 2% від суми покупки. Повертає нараховану суму."""
        bonus = self._money(Decimal(purchase_total) * self.ACCRUAL_RATE)
        acc = BonusAccount.objects.select_for_update().get(pk=self.pk)
        acc.balance += bonus
        acc.save(update_fields=['balance'])
        self.balance = acc.balance
        return bonus
