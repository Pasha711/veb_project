from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models


class Origin(models.Model):
    country = models.CharField('країна', max_length=80)
    region = models.CharField('регіон', max_length=80, blank=True)
    description = models.TextField('опис', blank=True)

    class Meta:
        verbose_name = 'регіон походження'
        verbose_name_plural = 'регіони походження'
        ordering = ('country', 'region')
        constraints = [
            models.UniqueConstraint(fields=('country', 'region'), name='unique_origin'),
        ]

    def __str__(self):
        return f'{self.country}, {self.region}' if self.region else self.country


class FlavorNote(models.Model):
    name = models.CharField('назва', max_length=50, unique=True)

    class Meta:
        verbose_name = 'смакова нота'
        verbose_name_plural = 'смакові ноти'
        ordering = ('name',)

    def __str__(self):
        return self.name


class Tea(models.Model):
    class TeaType(models.TextChoices):
        GREEN = 'green', 'зелений'
        BLACK = 'black', 'чорний'
        OOLONG = 'oolong', 'улун'
        WHITE = 'white', 'білий'
        PUERH = 'puerh', 'пуер'
        HERBAL = 'herbal', 'трав’яний'

    class Processing(models.TextChoices):
        STEAMED = 'steamed', 'пропарювання'
        PAN_FIRED = 'pan_fired', 'обсмаження в казані'
        SUN_DRIED = 'sun_dried', 'сушіння на сонці'
        ROLLED = 'rolled', 'скручування'
        PRESSED = 'pressed', 'пресування'
        SMOKED = 'smoked', 'копчення'
        DRIED = 'dried', 'сушіння'

    class Fermentation(models.TextChoices):
        NONE = 'none', 'неферментований'
        LIGHT = 'light', 'слабка'
        MEDIUM = 'medium', 'середня'
        FULL = 'full', 'повна'
        POST = 'post', 'постферментація'

    name = models.CharField('назва', max_length=120)
    description = models.TextField('опис', blank=True)
    tea_type = models.CharField('тип', max_length=20, choices=TeaType.choices)
    origin = models.ForeignKey(
        Origin, on_delete=models.PROTECT, related_name='teas', verbose_name='походження',
    )
    processing = models.CharField('спосіб обробки', max_length=20, choices=Processing.choices)
    fermentation = models.CharField('ступінь ферментації', max_length=20, choices=Fermentation.choices)
    flavor_notes = models.ManyToManyField(
        FlavorNote, related_name='teas', blank=True, verbose_name='смакові ноти',
    )
    weight_grams = models.PositiveIntegerField('вага, г', default=50, validators=[MinValueValidator(1)])
    price = models.DecimalField(
        'ціна, грн', max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))],
    )
    stock = models.PositiveIntegerField('залишок, шт', default=0)
    popularity = models.PositiveIntegerField(
        'продано, шт', default=0, help_text='Зростає з кожним оформленим замовленням.',
    )
    is_active = models.BooleanField('показувати в каталозі', default=True)
    created_at = models.DateTimeField('додано', auto_now_add=True)

    class Meta:
        verbose_name = 'чай'
        verbose_name_plural = 'чаї'
        ordering = ('name',)

    def __str__(self):
        return self.name

    @property
    def in_stock(self):
        return self.stock > 0
