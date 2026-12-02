from django.test import TestCase

from .models import Tea


class TeaSearchTests(TestCase):
    def setUp(self):
        Tea.objects.create(
            name="Milk Oolong", tea_type="oolong", country="Taiwan", price="129.90"
        )
        Tea.objects.create(
            name="Sencha", tea_type="green", country="Japan", price="99.00"
        )

    def test_search_finds_tea(self):
        response = self.client.get("/api/teas/", {"search": "oolong"})

        self.assertEqual(response.status_code, 200)
        teas = response.json()
        self.assertEqual(len(teas), 1)
        self.assertEqual(teas[0]["name"], "Milk Oolong")

    def test_search_returns_empty_list_when_no_match(self):
        response = self.client.get("/api/teas/", {"search": "matcha"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])