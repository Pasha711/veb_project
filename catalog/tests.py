from decimal import Decimal
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from users.models import User

from .models import FlavorNote, Origin, Tea

PASSWORD = 'Chai-12345'


def make_origin(country='Китай', region='Фуцзянь'):
    return Origin.objects.get_or_create(country=country, region=region)[0]


def make_tea(name='Те Гуань Інь', notes=(), **kw):
    data = {
        'tea_type': Tea.TeaType.OOLONG,
        'processing': Tea.Processing.ROLLED,
        'fermentation': Tea.Fermentation.LIGHT,
        'price': Decimal('300.00'),
        'stock': 10,
    }
    data.update(kw)
    if 'origin' not in data:
        data['origin'] = make_origin()
    tea = Tea.objects.create(name=name, **data)
    tea.flavor_notes.set([FlavorNote.objects.get_or_create(name=n)[0] for n in notes])
    return tea


def make_user(role=User.Role.CUSTOMER, email='ivan@example.com', phone='0971234567'):
    return User.objects.create_user(email=email, phone=phone, password=PASSWORD, role=role)


class CatalogDataMixin:
    def setUp(self):
        self.fujian = make_origin('Китай', 'Фуцзянь')
        self.japan = make_origin('Японія', 'Сідзуока')
        self.yunnan = make_origin('Китай', 'Юньнань')
        self.oolong = make_tea('Те Гуань Інь', origin=self.fujian, price=Decimal('320'),
                               popularity=5, notes=['квітковий'])
        self.sencha = make_tea('Сенча', origin=self.japan, tea_type=Tea.TeaType.GREEN,
                               processing=Tea.Processing.STEAMED, fermentation=Tea.Fermentation.NONE,
                               price=Decimal('230'), popularity=50, notes=['трав’яний'])
        self.puerh = make_tea('Шу пуер', origin=self.yunnan, tea_type=Tea.TeaType.PUERH,
                              processing=Tea.Processing.PRESSED, fermentation=Tea.Fermentation.POST,
                              price=Decimal('380'), popularity=20, notes=['землистий', 'квітковий'], stock=0)
        self.hidden = make_tea('Прихований чай', origin=self.fujian, is_active=False)


def names(response):
    return [tea['name'] for tea in response.data['results']]


class TeaListApiTests(CatalogDataMixin, APITestCase):
    def setUp(self):
        super().setUp()
        self.url = reverse('tea-list')

    def test_guest_sees_only_active_teas(self):
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(set(names(resp)), {'Те Гуань Інь', 'Сенча', 'Шу пуер'})

    def test_admin_sees_hidden_teas(self):
        self.client.force_authenticate(make_user(role=User.Role.ADMIN))
        self.assertIn('Прихований чай', names(self.client.get(self.url)))

    def test_search_by_name_ignores_case_for_cyrillic(self):
        self.assertEqual(names(self.client.get(self.url, {'search': 'сенча'})), ['Сенча'])

    def test_search_by_country_and_region(self):
        resp = self.client.get(self.url, {'search': 'китай'})
        self.assertEqual(set(names(resp)), {'Те Гуань Інь', 'Шу пуер'})
        self.assertEqual(names(self.client.get(self.url, {'search': 'юньнань'})), ['Шу пуер'])

    def test_search_without_results(self):
        self.assertEqual(names(self.client.get(self.url, {'search': 'матча'})), [])

    def test_filter_by_several_tea_types(self):
        resp = self.client.get(self.url, {'tea_type': 'green,puerh'})
        self.assertEqual(set(names(resp)), {'Сенча', 'Шу пуер'})

    def test_filter_by_processing_and_fermentation(self):
        self.assertEqual(names(self.client.get(self.url, {'processing': 'steamed'})), ['Сенча'])
        self.assertEqual(names(self.client.get(self.url, {'fermentation': 'post'})), ['Шу пуер'])

    def test_filter_by_flavor_returns_each_tea_once(self):
        resp = self.client.get(self.url, {'flavor': 'квітковий,землистий'})
        self.assertEqual(sorted(names(resp)), ['Те Гуань Інь', 'Шу пуер'])

    def test_filter_by_origin(self):
        self.assertEqual(names(self.client.get(self.url, {'origin': self.japan.pk})), ['Сенча'])

    def test_filters_combine(self):
        resp = self.client.get(self.url, {'search': 'китай', 'tea_type': 'oolong'})
        self.assertEqual(names(resp), ['Те Гуань Інь'])

    def test_ordering(self):
        self.assertEqual(names(self.client.get(self.url, {'ordering': 'price'})),
                         ['Сенча', 'Те Гуань Інь', 'Шу пуер'])
        self.assertEqual(names(self.client.get(self.url, {'ordering': '-price'})),
                         ['Шу пуер', 'Те Гуань Інь', 'Сенча'])

    def test_default_and_unknown_ordering_is_by_popularity(self):
        expected = ['Сенча', 'Шу пуер', 'Те Гуань Інь']
        self.assertEqual(names(self.client.get(self.url)), expected)
        self.assertEqual(names(self.client.get(self.url, {'ordering': 'stock; DROP TABLE'})), expected)


class TeaDetailApiTests(CatalogDataMixin, APITestCase):
    def test_detail_has_readable_fields(self):
        resp = self.client.get(reverse('tea-detail', args=[self.puerh.pk]))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['tea_type_display'], 'пуер')
        self.assertEqual(resp.data['origin_name'], 'Китай, Юньнань')
        self.assertEqual(sorted(resp.data['flavor_notes']), ['землистий', 'квітковий'])
        self.assertFalse(resp.data['in_stock'])

    def test_hidden_tea_is_not_found_for_guest(self):
        resp = self.client.get(reverse('tea-detail', args=[self.hidden.pk]))
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)


class TeaAdminApiTests(CatalogDataMixin, APITestCase):
    def setUp(self):
        super().setUp()
        self.url = reverse('tea-list')

    def payload(self, **kw):
        data = {
            'name': 'Ройбуш', 'tea_type': 'herbal', 'origin': self.japan.pk,
            'processing': 'dried', 'fermentation': 'full', 'flavor_notes': ['квітковий'],
            'price': '150.00', 'weight_grams': 100, 'stock': 5,
        }
        data.update(kw)
        return data

    def test_guest_cannot_create(self):
        resp = self.client.post(self.url, self.payload(), format='json')
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_customer_cannot_create(self):
        self.client.force_authenticate(make_user())
        resp = self.client.post(self.url, self.payload(), format='json')
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_creates_tea_and_cannot_set_popularity(self):
        self.client.force_authenticate(make_user(role=User.Role.ADMIN))
        resp = self.client.post(self.url, self.payload(popularity=999), format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED, resp.data)
        tea = Tea.objects.get(name='Ройбуш')
        self.assertEqual(tea.popularity, 0)
        self.assertEqual(list(tea.flavor_notes.values_list('name', flat=True)), ['квітковий'])

    def test_invalid_values_are_rejected(self):
        self.client.force_authenticate(make_user(role=User.Role.ADMIN))
        resp = self.client.post(self.url, self.payload(price='0', tea_type='coffee'), format='json')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('price', resp.data)
        self.assertIn('tea_type', resp.data)

    def test_admin_updates_and_deletes_tea(self):
        self.client.force_authenticate(make_user(role=User.Role.ADMIN))
        url = reverse('tea-detail', args=[self.sencha.pk])
        resp = self.client.patch(url, {'price': '199.90', 'is_active': False}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.sencha.refresh_from_db()
        self.assertEqual(self.sencha.price, Decimal('199.90'))
        self.assertFalse(self.sencha.is_active)
        self.assertEqual(self.client.delete(url).status_code, status.HTTP_204_NO_CONTENT)

    def test_customer_cannot_delete(self):
        self.client.force_authenticate(make_user())
        resp = self.client.delete(reverse('tea-detail', args=[self.sencha.pk]))
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)


class OriginApiTests(CatalogDataMixin, APITestCase):
    def test_origin_page_lists_its_active_teas(self):
        resp = self.client.get(reverse('origin-detail', args=[self.fujian.pk]))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['country'], 'Китай')
        self.assertEqual([t['name'] for t in resp.data['teas']], ['Те Гуань Інь'])

    def test_origin_list_is_public(self):
        resp = self.client.get(reverse('origin-list'))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data), 3)

    def test_cannot_delete_origin_with_teas(self):
        self.client.force_authenticate(make_user(role=User.Role.ADMIN))
        resp = self.client.delete(reverse('origin-detail', args=[self.fujian.pk]))
        self.assertEqual(resp.status_code, status.HTTP_409_CONFLICT)
        self.assertTrue(Origin.objects.filter(pk=self.fujian.pk).exists())

    def test_delete_empty_origin(self):
        self.client.force_authenticate(make_user(role=User.Role.ADMIN))
        empty = make_origin('Кенія', '')
        resp = self.client.delete(reverse('origin-detail', args=[empty.pk]))
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)

    def test_flavor_notes_list(self):
        resp = self.client.get(reverse('flavor-note-list'))
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data), 3)


class CatalogPagesTests(CatalogDataMixin, TestCase):
    def test_catalog_page_with_filters(self):
        resp = self.client.get(reverse('catalog:tea_list'), {'tea_type': 'green'})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Сенча')
        self.assertNotContains(resp, 'Те Гуань Інь')
        self.assertNotContains(resp, 'Прихований чай')

    def test_tea_page(self):
        resp = self.client.get(reverse('catalog:tea_detail', args=[self.puerh.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'немає в наявності')
        self.assertContains(resp, 'землистий')

    def test_hidden_tea_page_is_404(self):
        resp = self.client.get(reverse('catalog:tea_detail', args=[self.hidden.pk]))
        self.assertEqual(resp.status_code, 404)

    def test_origin_pages(self):
        self.assertEqual(self.client.get(reverse('catalog:origin_list')).status_code, 200)
        resp = self.client.get(reverse('catalog:origin_detail', args=[self.japan.pk]))
        self.assertContains(resp, 'Сенча')
        self.assertNotContains(resp, 'Шу пуер')


class SeedCommandTests(TestCase):
    def test_seed_can_run_twice_without_duplicates(self):
        call_command('seed_catalog', stdout=StringIO())
        count = Tea.objects.count()
        self.assertGreater(count, 10)
        call_command('seed_catalog', stdout=StringIO())
        self.assertEqual(Tea.objects.count(), count)
