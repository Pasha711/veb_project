from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from catalog.models import FlavorNote, Origin, Tea

T, P, F = Tea.TeaType, Tea.Processing, Tea.Fermentation

ORIGINS = {
    'fujian': ('Китай', 'Фуцзянь', 'Батьківщина улунів Уїшань, білого чаю та копченого Лапсанг Сушонга.'),
    'yunnan': ('Китай', 'Юньнань', 'Гірська провінція, звідки походить пуер.'),
    'zhejiang': ('Китай', 'Чжецзян', 'Регіон знаменитого зеленого чаю Лунцзін.'),
    'shizuoka': ('Японія', 'Сідзуока', 'Найбільший чайний регіон Японії, відомий пропареною сенчею.'),
    'darjeeling': ('Індія', 'Дарджилінг', 'Високогірні плантації біля підніжжя Гімалаїв.'),
    'assam': ('Індія', 'Ассам', 'Низинний регіон з насиченими солодовими чорними чаями.'),
    'nantou': ('Тайвань', 'Наньтоу', 'Високогірні тайванські улуни.'),
    'nuwara': ('Шрі-Ланка', 'Нувара-Елія', 'Цейлонський чай з найвищих плантацій острова.'),
    'cape': ('Південна Африка', 'Західний Кейп', 'Єдине місце, де росте ройбуш.'),
    'egypt': ('Єгипет', '', 'Квіти ромашки з долини Нілу.'),
}


TEAS = [
    ('Те Гуань Інь', T.OOLONG, 'fujian', P.ROLLED, F.LIGHT, ['квітковий', 'вершковий'], 50, '320', 40, 35,
     'Світлий улун з орхідейним ароматом і довгим солодким післясмаком.'),
    ('Да Хун Пао', T.OOLONG, 'fujian', P.PAN_FIRED, F.MEDIUM, ['горіховий', 'медовий'], 50, '450', 15, 22,
     'Скельний улун Уїшань з глибоким смаком печених фруктів.'),
    ('Молочний улун', T.OOLONG, 'nantou', P.ROLLED, F.LIGHT, ['вершковий', 'квітковий'], 50, '290', 25, 41,
     'Тайванський Цзінь Сюань з природним вершковим ароматом.'),
    ('Лунцзін', T.GREEN, 'zhejiang', P.PAN_FIRED, F.NONE, ['горіховий', 'трав’яний'], 50, '260', 30, 50,
     'Плоский зелений чай «Колодязь дракона» з каштановими нотами.'),
    ('Сенча', T.GREEN, 'shizuoka', P.STEAMED, F.NONE, ['трав’яний', 'цитрусовий'], 50, '230', 50, 44,
     'Класичний японський зелений чай, пропарений одразу після збору.'),
    ('Срібні голки', T.WHITE, 'fujian', P.SUN_DRIED, F.LIGHT, ['медовий', 'квітковий'], 50, '520', 10, 12,
     'Бай Хао Інь Чжень — лише нерозкриті бруньки чайного куща.'),
    ('Бай Му Дань', T.WHITE, 'fujian', P.SUN_DRIED, F.LIGHT, ['фруктовий', 'медовий'], 50, '280', 20, 18,
     'Білий чай з бруньок і молодих листків, м’який і солодкий.'),
    ('Дарджилінг перший збір', T.BLACK, 'darjeeling', P.ROLLED, F.FULL, ['квітковий', 'фруктовий'], 50, '340', 18, 27,
     'Весняний чай з мускатним ароматом.'),
    ('Ассам TGFOP', T.BLACK, 'assam', P.ROLLED, F.FULL, ['солодовий', 'медовий'], 100, '210', 60, 38,
     'Міцний чорний чай з золотистими типсами, добре поєднується з молоком.'),
    ('Лапсанг Сушонг', T.BLACK, 'fujian', P.SMOKED, F.FULL, ['димний', 'пряний'], 50, '240', 22, 15,
     'Чорний чай, копчений на соснових дровах.'),
    ('Цейлон OP', T.BLACK, 'nuwara', P.ROLLED, F.FULL, ['цитрусовий', 'квітковий'], 100, '190', 35, 33,
     'Яскравий високогірний цейлонський чай.'),
    ('Шу пуер', T.PUERH, 'yunnan', P.PRESSED, F.POST, ['землистий', 'горіховий'], 100, '380', 12, 20,
     'Пресований млинець з насиченим темним настоєм.'),
    ('Шен пуер', T.PUERH, 'yunnan', P.PRESSED, F.POST, ['фруктовий', 'трав’яний'], 100, '420', 8, 9,
     'Світлий пуер, смак якого змінюється з роками витримки.'),
    ('Ройбуш', T.HERBAL, 'cape', P.DRIED, F.FULL, ['медовий', 'горіховий'], 100, '150', 45, 30,
     'Безкофеїновий напій з південноафриканського куща.'),
    ('Ромашка', T.HERBAL, 'egypt', P.DRIED, F.NONE, ['квітковий', 'медовий'], 50, '90', 70, 26,
     'Цілі квіти ромашки для спокійного вечора.'),
]


class Command(BaseCommand):
    help = 'Наповнює каталог демонстраційними чаями, регіонами та смаковими нотами.'

    @transaction.atomic
    def handle(self, *args, **options):
        origins = {}
        for key, (country, region, description) in ORIGINS.items():
            origins[key], _ = Origin.objects.update_or_create(
                country=country, region=region, defaults={'description': description},
            )

        for (name, tea_type, origin, processing, fermentation, notes,
             weight, price, stock, popularity, description) in TEAS:
            tea, _ = Tea.objects.update_or_create(name=name, defaults={
                'tea_type': tea_type,
                'origin': origins[origin],
                'processing': processing,
                'fermentation': fermentation,
                'weight_grams': weight,
                'price': Decimal(price),
                'stock': stock,
                'popularity': popularity,
                'description': description,
                'is_active': True,
            })
            tea.flavor_notes.set([FlavorNote.objects.get_or_create(name=n)[0] for n in notes])

        self.stdout.write(self.style.SUCCESS(
            f'Готово: регіонів {Origin.objects.count()}, чаїв {Tea.objects.count()}, '
            f'смакових нот {FlavorNote.objects.count()}.'
        ))
