from decimal import Decimal
from urllib.parse import parse_qs, urlsplit

from django.test import SimpleTestCase, TestCase, override_settings

from store.models import CatalogueCategory, CatalogueProduct, QuoteRequest
from store.sheets import CATALOGUE, DEFAULT_SHEET, parse_selection


EXAMPLE = {"sheet": DEFAULT_SHEET, "profile": "ridge", "a": "165", "b": "165",
           "length": "2000", "quantity": "1"}


@override_settings(SHEET_FABRICATION_TETRI_PER_M=200)
class SheetPrices(SimpleTestCase):
    def test_only_actual_combinations(self):
        coloured = [v for v in CATALOGUE.values() if v["ral"] != "-"]
        self.assertEqual(len(coloured), 46)
        self.assertEqual(len({v["ral"] for v in coloured}), 11)
        self.assertEqual({v["width"] for v in coloured}, {1250})
        self.assertEqual(len(CATALOGUE) - len(coloured), 18)
        self.assertEqual(CATALOGUE["texture-50-1250-7016"]["rate"], 1510)
        self.assertEqual(CATALOGUE["gloss-50-1250-7024"]["rate"], 1410)
        self.assertEqual(CATALOGUE["gloss-35-1250-7024"]["rate"], 980)
        self.assertEqual(CATALOGUE["gloss-40-1250-7024"]["rate"], 1130)
        self.assertEqual(CATALOGUE["gloss-45-1250-7024"]["rate"], 1270)
        self.assertEqual(CATALOGUE["texture-45-1250-7016"]["rate"], 1370)
        self.assertEqual(CATALOGUE["gloss-45-1250-5002"]["origin"], "cn")
        self.assertEqual(CATALOGUE["gloss-45-1250-9006-kr"]["rate"], 1990)
        self.assertEqual(CATALOGUE["texture-45-1250-9006-kr"]["origin"], "kr")
        self.assertNotIn("texture-35-1250-3005", CATALOGUE)
        self.assertNotIn("zinc-50-1000--", CATALOGUE)
        for key in CATALOGUE:
            self.assertGreater(parse_selection(dict(EXAMPLE, sheet=key)).estimate()["total"], 0)

    def test_one_piece_and_four_pieces(self):
        quote = parse_selection(EXAMPLE).estimate()
        self.assertEqual(quote["material"], Decimal("9.77"))
        self.assertEqual(quote["work"], Decimal("4.00"))
        self.assertEqual(quote["total"], Decimal("13.77"))
        self.assertEqual(quote["whole"], Decimal("41.00"))
        self.assertEqual((quote["strips"], quote["trim"], quote["sheets"]), (3, 260, 1))
        order = parse_selection(dict(EXAMPLE, quantity="4")).estimate()
        self.assertEqual(order["total"], Decimal("55.07"))
        self.assertEqual(order["whole"], Decimal("90.00"))
        self.assertEqual(order["sheets"], 2)
        self.assertEqual(order["unit"], Decimal("13.77"))

    def test_stock_width_and_exact_fit(self):
        sheet = dict(EXAMPLE, sheet="zinc-45-1000--", a="500", b="500")
        result = parse_selection(sheet).estimate()
        self.assertEqual(result["trim"], 0)
        self.assertEqual(result["total"], result["whole"])
        with self.assertRaisesRegex(ValueError, "width"):
            parse_selection(dict(sheet, b="501"))
        self.assertEqual(parse_selection(dict(sheet, sheet="zinc-45-1250--", b="501")).width, 1001)

    def test_bad_parameters(self):
        for values in ({"sheet":"unknown"}, {"profile":"no"}, {"quantity":"2.5"}, {"a":"-1"},
                       {"b":"0"}, {"length":"15001"}, {"length":"199"}, {"a":"1000","b":"251"},
                       {"quantity":"100001"}, {"quantity":"0"}, {"length":"1000e1"}, {"profile":"u"}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                parse_selection({**EXAMPLE, **values})

    @override_settings(SHEET_FABRICATION_TETRI_PER_M=350)
    def test_fabrication_setting_and_unused_sides(self):
        item = parse_selection(dict(EXAMPLE, profile="flat", a="400", b="1234", c="200"))
        self.assertEqual(item.width, 400)
        self.assertEqual(item.estimate()["work"], Decimal("7.00"))


@override_settings(LIMONA_DEV_MODE=False, QUOTE_REQUESTS_ENABLED=True,
                   SHEET_FABRICATION_TETRI_PER_M=200)
class SheetViews(TestCase):
    def setUp(self):
        category = CatalogueCategory.objects.create(slug="sheet", name_ka="კატალოგი")
        self.product = CatalogueProduct.objects.create(category=category, slug="ridge", name_ka="კეხი",
                                                       name_en="Ridge cap", published=True)

    def test_locales_and_prefill(self):
        for prefix in ("/", "/ru/", "/en/"):
            path = prefix + "calculator/"
            self.assertContains(self.client.get(prefix), 'href="' + path + '"')
            self.assertContains(self.client.get(prefix + "products/"), 'href="' + path + '"')
            result = self.client.get(path, dict(EXAMPLE, price="999.99"))
            self.assertEqual(result["X-Robots-Tag"], "noindex, follow")
            self.assertEqual(result.context["result"]["total"], Decimal("13.77"))
            self.assertNotContains(result, "999.99")
            url = result.context["quote_link"]
            self.assertTrue(url.startswith(prefix + "quote/?"))
            self.assertEqual(parse_qs(urlsplit(url).query), {k:[v] for k,v in EXAMPLE.items()})
            initial = self.client.get(url).context["form"].initial
            self.assertEqual(initial["color"], "RAL 9005")
            self.assertIn("1250", initial["material"])
            self.assertIn("2000", initial["dimensions"])
            self.assertTrue(initial["thickness"].startswith("0.50"))
            self.assertEqual(initial["quantity"], 1)
        self.assertFalse(QuoteRequest.objects.exists())

    def test_product_limits_and_quote_config(self):
        self.product.profile = "u"
        self.product.dimension_limits = {"a": [100, 240], "length": [1100, 2100]}
        self.product.save()
        args = dict(EXAMPLE, profile="u", c="120", quantity="3")
        path = "/en/calculator/ridge/"
        self.assertContains(self.client.get("/en/products/ridge/"), 'href="' + path + '"')
        result = self.client.get(path, args)
        self.assertEqual(result.context["selection"].width, 450)
        self.assertTrue(result.context["quote_link"].startswith("/en/quote/ridge/?"))
        form = self.client.get(result.context["quote_link"]).context["form"]
        self.assertEqual(form.initial["dim_c"], 120)
        self.assertEqual(form.initial["dim_length"], 3000)
        self.assertEqual(form.initial["quantity"], 3)
        for bad in ({"a":"241"}, {"sheet":"x"}, {"profile":"flat"}, {"length":"2200"}):
            params = {**args, **bad}
            if "length" in bad:
                # Ridge uses fixed 3000 mm stock length; calculator falls back to 3000 mm, quote rejects invalid length.
                self.assertEqual(self.client.get(path, params).context["selection"].dimensions["length"], 3000)
            else:
                self.assertIsNone(self.client.get(path, params).context["quote_link"])
            self.assertEqual(self.client.get("/en/quote/ridge/", params).context["form"].initial, {})

    def test_complex_component_only_offers_material(self):
        self.product.slug = "elbow"
        self.product.save()
        response = self.client.get("/calculator/elbow/")
        self.assertNotContains(response, 'id="sheet-prices"')
        self.assertIsNone(response.context["result"])
        form = self.client.get(response.context["quote_link"]).context["form"]
        self.assertNotIn("dimensions", form.initial)
        self.assertEqual(form.initial["color"], "RAL 9005")
        self.assertIsNone(self.client.get("/calculator/elbow/", EXAMPLE).context["quote_link"])

    def test_visibility(self):
        self.product.published = False
        self.product.save()
        self.assertEqual(self.client.get("/calculator/ridge/").status_code, 404)
        self.product.published = True
        self.product.save()
        self.product.category.active = False
        self.product.category.save()
        self.assertEqual(self.client.get("/calculator/ridge/").status_code, 404)

    @override_settings(QUOTE_REQUESTS_ENABLED=False)
    def test_disabled_quote(self):
        response = self.client.get("/calculator/")
        self.assertNotContains(response, 'id="sheet-quote"')
        self.assertContains(response, 'id="selection-summary"')
