from decimal import Decimal

import django.core.validators
import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models


def copy_country_to_origin(apps, schema_editor):
    Tea = apps.get_model('catalog', 'Tea')
    Origin = apps.get_model('catalog', 'Origin')
    for tea in Tea.objects.all():
        origin, _ = Origin.objects.get_or_create(country=tea.country or 'Невідомо', region='')
        tea.origin = origin
        tea.save(update_fields=['origin'])


class Migration(migrations.Migration):

    dependencies = [
        ('catalog', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='Origin',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('country', models.CharField(max_length=80, verbose_name='країна')),
                ('region', models.CharField(blank=True, max_length=80, verbose_name='регіон')),
                ('description', models.TextField(blank=True, verbose_name='опис')),
            ],
            options={
                'verbose_name': 'регіон походження',
                'verbose_name_plural': 'регіони походження',
                'ordering': ('country', 'region'),
                'constraints': [models.UniqueConstraint(fields=('country', 'region'), name='unique_origin')],
            },
        ),
        migrations.CreateModel(
            name='FlavorNote',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=50, unique=True, verbose_name='назва')),
            ],
            options={
                'verbose_name': 'смакова нота',
                'verbose_name_plural': 'смакові ноти',
                'ordering': ('name',),
            },
        ),

        migrations.AddField(
            model_name='tea',
            name='origin',
            field=models.ForeignKey(
                null=True, on_delete=django.db.models.deletion.PROTECT,
                related_name='teas', to='catalog.origin', verbose_name='походження',
            ),
        ),
        migrations.RunPython(copy_country_to_origin, migrations.RunPython.noop),
        migrations.RemoveField(
            model_name='tea',
            name='country',
        ),
        migrations.AlterField(
            model_name='tea',
            name='origin',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name='teas', to='catalog.origin', verbose_name='походження',
            ),
        ),

        migrations.AlterModelOptions(
            name='tea',
            options={'ordering': ('name',), 'verbose_name': 'чай', 'verbose_name_plural': 'чаї'},
        ),
        migrations.AlterField(
            model_name='tea',
            name='name',
            field=models.CharField(max_length=120, verbose_name='назва'),
        ),
        migrations.AlterField(
            model_name='tea',
            name='tea_type',
            field=models.CharField(
                choices=[
                    ('green', 'зелений'), ('black', 'чорний'), ('oolong', 'улун'),
                    ('white', 'білий'), ('puerh', 'пуер'), ('herbal', 'трав’яний'),
                ],
                max_length=20, verbose_name='тип',
            ),
        ),
        migrations.AlterField(
            model_name='tea',
            name='price',
            field=models.DecimalField(
                decimal_places=2, max_digits=8, verbose_name='ціна, грн',
                validators=[django.core.validators.MinValueValidator(Decimal('0.01'))],
            ),
        ),

        migrations.AddField(
            model_name='tea',
            name='description',
            field=models.TextField(blank=True, verbose_name='опис'),
        ),
        migrations.AddField(
            model_name='tea',
            name='processing',
            field=models.CharField(
                choices=[
                    ('steamed', 'пропарювання'), ('pan_fired', 'обсмаження в казані'),
                    ('sun_dried', 'сушіння на сонці'), ('rolled', 'скручування'),
                    ('pressed', 'пресування'), ('smoked', 'копчення'), ('dried', 'сушіння'),
                ],
                default='rolled', max_length=20, verbose_name='спосіб обробки',
            ),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name='tea',
            name='fermentation',
            field=models.CharField(
                choices=[
                    ('none', 'неферментований'), ('light', 'слабка'), ('medium', 'середня'),
                    ('full', 'повна'), ('post', 'постферментація'),
                ],
                default='medium', max_length=20, verbose_name='ступінь ферментації',
            ),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name='tea',
            name='flavor_notes',
            field=models.ManyToManyField(
                blank=True, related_name='teas', to='catalog.flavornote', verbose_name='смакові ноти',
            ),
        ),
        migrations.AddField(
            model_name='tea',
            name='weight_grams',
            field=models.PositiveIntegerField(
                default=50, validators=[django.core.validators.MinValueValidator(1)], verbose_name='вага, г',
            ),
        ),
        migrations.AddField(
            model_name='tea',
            name='stock',
            field=models.PositiveIntegerField(default=0, verbose_name='залишок, шт'),
        ),
        migrations.AddField(
            model_name='tea',
            name='popularity',
            field=models.PositiveIntegerField(
                default=0, help_text='Зростає з кожним оформленим замовленням.', verbose_name='продано, шт',
            ),
        ),
        migrations.AddField(
            model_name='tea',
            name='is_active',
            field=models.BooleanField(default=True, verbose_name='показувати в каталозі'),
        ),
        migrations.AddField(
            model_name='tea',
            name='created_at',
            field=models.DateTimeField(auto_now_add=True, default=django.utils.timezone.now, verbose_name='додано'),
            preserve_default=False,
        ),
    ]
