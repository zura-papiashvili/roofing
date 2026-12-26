from urllib.parse import urlencode
"""Three-language catalogue and public SEO. No legacy checkout."""
from xml.etree.ElementTree import Element, SubElement, tostring
from django.conf import settings
from django.core.paginator import Paginator
from django.http import HttpResponse, HttpResponseNotModified, Http404
from django.utils.http import quote_etag
import hashlib
import json
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_safe
from django.utils.translation import override
from store.models import CatalogueCategory, CatalogueProduct, CataloguePhoto
from store.configurator import configuration
from store.sheets import SWATCHES
from django.db.models import Case, When, Value, BooleanField, OuterRef, Subquery

COPY = {
  "ka": {
    "brand": "ლიმონა",
    "nav_home": "მთავარი",
    "nav_products": "პროდუქცია",
    "nav_contact": "კონტაქტი",
    "title": "ლიმონა (LIMONA) | სახურავის აქსესუარების წარმოება",
    "heading": "სახურავის აქსესუარების წარმოება",
    "intro": "სახურავის აქსესუარები პირდაპირ მწარმოებლისგან. მოგვწერეთ სასურველი დეტალის, ზომებისა და რაოდენობის შესახებ.",
    "eyebrow": "ლითონის დეტალები • თბილისი",
    "browse": "პროდუქციის ნახვა",
    "quote": "შეკვეთის პირობები",
    "featured": "ჩვენი პროდუქცია",
    "catalog_intro": "დაათვალიერეთ კატალოგი და შეარჩიეთ საჭირო დეტალები.",
    "empty": "კატალოგი შევსების პროცესშია. ასორტიმენტის დასაზუსტებლად დაგვიკავშირდით.",
    "how": "როგორ შევუკვეთოთ",
    "step1": "შეარჩიეთ დეტალი",
    "step2": "მოგვაწოდეთ ზომები",
    "step3": "დააზუსტეთ ფასი და ვადა",
    "step1_text": "მოძებნეთ სასურველი პროდუქტი ან მოგვწერეთ მისი აღწერა.",
    "step2_text": "მიუთითეთ ზომები, მასალა, ფერი და რაოდენობა.",
    "step3_text": "შეკვეთამდე საწარმოსთან შეათანხმეთ ყველა პირობა.",
    "contact": "დაგვიკავშირდით",
    "call": "დარეკვა",
    "facebook": "Facebook-ზე მოწერა",
    "location": "თბილისი, დავით გურამიშვილის გამზირი 188 ე",
    "all": "ყველა კატეგორია",
    "search": "პროდუქტის ძიება",
    "filter": "ძებნა",
    "details": "დეტალურად",
    "price_request": "ფასი მოთხოვნით",
    "material": "მასალა",
    "dimensions": "ზომები",
    "thickness": "სისქე",
    "colors": "ფერები",
    "back": "კატალოგში დაბრუნება",
    "specs": "ტექნიკური მონაცემები",
    "no_results": "პროდუქტი ვერ მოიძებნა.",
    "footer": "სახურავის აქსესუარების წარმოება",
    "nav_label": "ენის არჩევა",
    "page": "გვერდი",
    "prev": "წინა",
    "next": "შემდეგი"
  },
  "ru": {
    "brand": "Лимона",
    "nav_home": "Главная",
    "nav_products": "Каталог",
    "nav_contact": "Контакты",
    "title": "Лимона (LIMONA) | Производство кровельных аксессуаров",
    "heading": "Производство кровельных аксессуаров",
    "intro": "Кровельные аксессуары напрямую от производителя. Сообщите нам нужную деталь, размеры и количество.",
    "eyebrow": "Металлические детали • Тбилиси",
    "browse": "Смотреть каталог",
    "quote": "Условия заказа",
    "featured": "Наша продукция",
    "catalog_intro": "Просмотрите каталог и выберите необходимые детали.",
    "empty": "Каталог наполняется. Свяжитесь с нами, чтобы уточнить ассортимент.",
    "how": "Как сделать заказ",
    "step1": "Выберите деталь",
    "step2": "Укажите размеры",
    "step3": "Уточните цену и сроки",
    "step1_text": "Найдите изделие или пришлите его описание.",
    "step2_text": "Укажите размеры, материал, цвет и количество.",
    "step3_text": "Согласуйте условия с производителем до заказа.",
    "contact": "Свяжитесь с нами",
    "call": "Позвонить",
    "facebook": "Написать в Facebook",
    "location": "Тбилиси, Гурамишвили 188 Е",
    "all": "Все категории",
    "search": "Поиск продукции",
    "filter": "Найти",
    "details": "Подробнее",
    "price_request": "Цена по запросу",
    "material": "Материал",
    "dimensions": "Размеры",
    "thickness": "Толщина",
    "colors": "Цвета",
    "back": "Вернуться в каталог",
    "specs": "Характеристики",
    "no_results": "Изделия не найдены.",
    "footer": "Производство кровельных аксессуаров",
    "nav_label": "Выбор языка",
    "page": "Страница",
    "prev": "Назад",
    "next": "Далее"
  },
  "en": {
    "brand": "LIMONA",
    "nav_home": "Home",
    "nav_products": "Products",
    "nav_contact": "Contact",
    "title": "LIMONA | Roofing accessories manufacturer",
    "heading": "Roofing accessories made for your project",
    "intro": "Roofing accessories directly from the manufacturer. Tell us the part, dimensions and quantity you need.",
    "eyebrow": "Sheet metal components • Tbilisi",
    "browse": "Explore products",
    "quote": "Ordering information",
    "featured": "Our products",
    "catalog_intro": "Browse the catalogue and find the components for your project.",
    "empty": "Our catalogue is being updated. Contact us to confirm availability.",
    "how": "How to order",
    "step1": "Choose a component",
    "step2": "Share your dimensions",
    "step3": "Confirm price and lead time",
    "step1_text": "Find the product or send us a description of the part.",
    "step2_text": "Specify dimensions, material, colour and quantity.",
    "step3_text": "Confirm the order details directly with the manufacturer.",
    "contact": "Contact us",
    "call": "Call us",
    "facebook": "Message on Facebook",
    "location": "Tbilisi, 188 E Guramishvili",
    "all": "All categories",
    "search": "Search products",
    "filter": "Search",
    "details": "View details",
    "price_request": "Price on request",
    "material": "Material",
    "dimensions": "Dimensions",
    "thickness": "Thickness",
    "colors": "Colours",
    "back": "Back to catalogue",
    "specs": "Specifications",
    "no_results": "No products found.",
    "footer": "Roofing accessories manufacturer",
    "nav_label": "Choose language",
    "page": "Page",
    "prev": "Previous",
    "next": "Next"
  }
}
VISIT_COPY = {
    "ka": {"visit_city":"თბილისი","visit_heading":"ეწვიეთ ჩვენს საწარმოს","visit_text":"ადგილზე შეათანხმეთ დეტალის ფორმა, მასალა, ფერი, ზომები და დამზადების პირობები.","visit_hours":"მოსვლამდე დაგვირეკეთ სამუშაო საათების დასაზუსტებლად.","directions":"მისამართი რუკაზე","bring_heading":"რა მოვიტანოთ?","bring_size":"სასურველი ზომები","bring_photo":"ფოტო ან ესკიზი, თუ გაქვთ","bring_quantity":"სავარაუდო რაოდენობა","meter":"მ","piece":"ცალი","visit_cta":"საწარმოში მოსვლა"},
    "ru": {"visit_city":"Тбилиси","visit_heading":"Посетите наше производство","visit_text":"На месте согласуйте форму, материал, цвет, размеры и условия изготовления.","visit_hours":"Перед визитом позвоните, чтобы уточнить часы работы.","directions":"Адрес на карте","bring_heading":"Что взять с собой?","bring_size":"Нужные размеры","bring_photo":"Фото или эскиз, если есть","bring_quantity":"Примерное количество","meter":"м","piece":"шт.","visit_cta":"Посетить производство"},
    "en": {"visit_city":"Tbilisi","visit_heading":"Visit our workshop","visit_text":"Discuss the shape, material, colour, dimensions and manufacturing requirements in person.","visit_hours":"Please call before visiting to confirm opening hours.","directions":"Address on map","bring_heading":"What to bring","bring_size":"Required dimensions","bring_photo":"A photo or sketch, if available","bring_quantity":"Approximate quantity","meter":"m","piece":"piece","visit_cta":"Visit our workshop"},
}
for lang, visit_copy in VISIT_COPY.items():
    COPY[lang].update(visit_copy)

MARKET_COPY = {
  "ka": {
    "title": "სახურავის ხელოსანი და თუნუქის დეტალები | ლიმონა",
    "meta_description": "სახურავის ხელოსანი და თუნუქის სახელოსნო თბილისში. საწვიმარი ღარები (ჟოლობები), წყალსაწრეტი მილები და სახურავის აქსესუარები თქვენი ზომებით.",
    "intro": "ლიმონა თუნუქის სახელოსნო და გამოცდილი სახურავის ხელოსანია თბილისში, დავით გურამიშვილის გამზირზე 188 ე. ვამზადებთ საწვიმარ ღარებს (ჟოლობებს), წყალსაწრეტ მილებსა და სახურავის აქსესუარებს თქვენი ზომებით.",
    "why": "რატომ LIMONA?",
    "benefits": [
      [
        "50-წლიანი გამოცდილება",
        "ხელოსნის მრავალწლიანი პროფესიული გამოცდილება თუნუქის დამუშავებაში."
      ],
      [
        "ინდივიდუალური ზომები",
        "დეტალის ფორმა და ზომები შეუთანხმეთ უშუალოდ მწარმოებელს."
      ],
      [
        "აზომვა და მიწოდება",
        "ადგილზე ზომების აღება და მიწოდება წინასწარი შეთანხმებით."
      ],
      [
        "საბითუმო შეკვეთები",
        "შეათანხმეთ რაოდენობა, ფერი და დამზადების ვადა."
      ]
    ],
    "faq_heading": "ხშირად დასმული კითხვები",
    "faq": [
      [
        "გჭირდებათ სახურავის ხელოსანი თბილისში?",
        "ჩვენს სახელოსნოში 50-წლიანი გამოცდილების თუნუქის და სახურავის ხელოსანი დაგეხმარებათ დეტალების შერჩევაში, ადგილზე აზომვაში და ინდივიდუალური ზომებით დამზადებაში. წინასწარ დაგვირეკეთ კონსულტაციისთვის."
      ],
      [
        "რა ზომები გჭირდებათ ჟოლობის დასამზადებლად?",
        "მოგვწერეთ ღარის სიგანე, სიგრძე და რაოდენობა. თუ არსებულ ღარს ცვლით, გამოგვიგზავნეთ მისი განივი ჭრილის ფოტო ან ზომებიანი ესკიზი."
      ],
      [
        "როგორ განისაზღვრება თუნუქის დეტალის ფასი?",
        "ფასი დამოკიდებულია ზომებზე, ფორმაზე, მასალაზე, სისქეზე, საფარსა და რაოდენობაზე. ზუსტი ფასი შეათანხმეთ საწარმოსთან."
      ],
      [
        "შეიძლება ინდივიდუალური ზომებით დამზადება?",
        "დიახ. მოგვაწოდეთ ზომები და, თუ გაქვთ, ფოტო ან ესკიზი."
      ],
      [
        "სად ამზადებთ საწვიმარ ღარებს თბილისში?",
        "ჟოლობებსა და წყალსაწრეტ მილებს ჩვენს სახელოსნოში ვამზადებთ. მისამართია თბილისი, დავით გურამიშვილის გამზირი 188 ე. მოსვლამდე დაგვირეკეთ სამუშაო საათების დასაზუსტებლად."
      ]
    ],
    "catalog_title": "სახურავის აქსესუარების კატალოგი | LIMONA",
    "catalog_description": "სახურავისა და თუნუქის დეტალების კატალოგი. შეარჩიეთ პროდუქტი და შეათანხმეთ ზომები, ფასი და დამზადების პირობები თბილისში."
  },
  "ru": {
    "title": "Кровельные аксессуары в Тбилиси | Лимона (LIMONA)",
    "meta_description": "Кровельные аксессуары, водосточные жёлоба и трубы по индивидуальным размерам напрямую от производителя в Тбилиси. Цех Лимона.",
    "intro": "Кровельные аксессуары и детали из листового металла по индивидуальным размерам напрямую от производителя в Тбилиси. Согласуйте форму, материал, цвет, цену и сроки изготовления.",
    "why": "Почему LIMONA?",
    "benefits": [
      [
        "50 лет опыта",
        "Многолетний профессиональный опыт мастера в обработке листового металла."
      ],
      [
        "Индивидуальные размеры",
        "Согласуйте форму и размеры непосредственно с производителем."
      ],
      [
        "Замеры и доставка",
        "Замеры на месте и доставка по предварительному согласованию."
      ],
      [
        "Оптовые заказы",
        "Согласуйте количество, цвет и сроки изготовления."
      ]
    ],
    "faq_heading": "Частые вопросы",
    "faq": [
      [
        "От чего зависит цена детали?",
        "Цена зависит от размеров, формы, материала, толщины, покрытия и количества. Точную стоимость согласуйте с производителем."
      ],
      [
        "Можно ли изготовить детали по индивидуальным размерам?",
        "Да. Сообщите размеры и предоставьте фото или эскиз, если они есть."
      ],
      [
        "Где находится производство?",
        "Тбилиси, проспект Давида Гурамишвили, 188 Е. Перед визитом уточните часы работы по телефону."
      ]
    ],
    "catalog_title": "Каталог кровельных аксессуаров | LIMONA",
    "catalog_description": "Каталог кровельных элементов и деталей из листового металла. Согласуйте размеры, стоимость и условия изготовления в Тбилиси."
  },
  "en": {
    "title": "Roofing Accessories & Sheet Metal in Tbilisi | LIMONA",
    "meta_description": "Custom roofing accessories, rainwater gutters and downpipes made directly by our sheet metal workshop in Tbilisi, Georgia.",
    "intro": "Custom roofing accessories and sheet metal components directly from the manufacturer in Tbilisi. Contact us to discuss the shape, material, colour, price and production time.",
    "why": "Why LIMONA?",
    "benefits": [
      [
        "50 years of experience",
        "Decades of professional sheet metal experience from our craftsman."
      ],
      [
        "Custom dimensions",
        "Discuss the shape and measurements directly with the manufacturer."
      ],
      [
        "Measuring and delivery",
        "On-site measurements and delivery by prior arrangement."
      ],
      [
        "Wholesale orders",
        "Discuss the quantity, colour and production time."
      ]
    ],
    "faq_heading": "Frequently asked questions",
    "faq": [
      [
        "How is the price of a component calculated?",
        "The price depends on dimensions, shape, material, thickness, coating and quantity. Confirm the final price with the workshop."
      ],
      [
        "Can I order custom sizes?",
        "Yes. Provide your measurements and a photo or sketch if available."
      ],
      [
        "Where is the workshop?",
        "188 E David Guramishvili Avenue, Tbilisi. Please call before visiting to confirm opening hours."
      ]
    ],
    "catalog_title": "Roofing accessories catalogue | LIMONA",
    "catalog_description": "Explore roofing accessories and sheet metal components. Confirm custom dimensions, prices and manufacturing requirements in Tbilisi."
  }
}
for lang, market_copy in MARKET_COPY.items():
    COPY[lang].update(market_copy)

ESTIMATE_COPY = {
  "ka": {
    "estimate_title": "სავარაუდო ღირებულება",
    "estimate_quantity": "რაოდენობა",
    "estimate_unit": "საზომი ერთეული",
    "estimate_total": "სავარაუდო ჯამი",
    "estimate_note": "ეს არის მხოლოდ მითითებული ერთეულის ფასის მიხედვით გამოთვლილი თანხა. საბოლოო ფასზე შეთანხმდით საწარმოსთან.",
    "estimate_invalid": "მიუთითეთ დადებითი რაოდენობა."
  },
  "ru": {
    "estimate_title": "Ориентировочная стоимость",
    "estimate_quantity": "Количество",
    "estimate_unit": "Единица измерения",
    "estimate_total": "Ориентировочная сумма",
    "estimate_note": "Расчёт только по указанной цене за единицу. Окончательную стоимость согласуйте с производителем.",
    "estimate_invalid": "Укажите положительное количество."
  },
  "en": {
    "estimate_title": "Estimated cost",
    "estimate_quantity": "Quantity",
    "estimate_unit": "Unit",
    "estimate_total": "Estimated total",
    "estimate_note": "This is an estimate using the listed unit price only. Confirm the final price with the workshop.",
    "estimate_invalid": "Enter a positive quantity."
  }
}
for lang, estimate_copy in ESTIMATE_COPY.items():
    COPY[lang].update(estimate_copy)

MAPS_URL = "https://maps.app.goo.gl/947jMLUvWMvmon7S9?g_st=ac"

HOME_PATHS = {"ka": "/", "ru": "/ru/", "en": "/en/"}
FACEBOOK_URL = "https://www.facebook.com/VakhoRoof"
PHONE = "+995597772594"


def public_url(path):
    return settings.PUBLIC_ORIGIN.rstrip("/") + path


def catalogue_path(lang, suffix=""):
    return HOME_PATHS[lang] + suffix


def products():
    return CatalogueProduct.objects.filter(published=True, category__active=True).select_related("category").defer("photo_data").annotate(has_uploaded_photo=Case(When(photo_data=b"", then=Value(False)), default=Value(True), output_field=BooleanField()), first_gallery_id=Subquery(CataloguePhoto.objects.filter(product_id=OuterRef("pk")).order_by("position", "id").values("id")[:1]))


def card(product, lang):
    return {"slug": product.slug, "name": getattr(product, "name_" + lang),
            "description": getattr(product, "description_" + lang),
            "category": getattr(product.category, "name_" + lang),
            "category_url": catalogue_path(lang, "categories/" + product.category.slug + "/"),
            "url": catalogue_path(lang, "products/" + product.slug + "/"),
            "calculator_url": catalogue_path(lang, "calculator/" + product.slug + "/"),
            "quote_url": catalogue_path(lang, "quote/" + product.slug + "/"),
            "image": "/photos/" + product.slug + "/" if product.has_uploaded_photo else (product.image_url if product.image_url.startswith("https://") else ("/gallery-photo/" + str(product.first_gallery_id) + "/" if product.first_gallery_id else "")),
            "price": product.price, "price_per_meter": product.price_per_meter, "price_per_piece": product.price_per_piece, "material": product.material, "dimensions": product.dimensions,
            "thickness": product.thickness, "colors": product.colors}


def _json_ld(data):
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


def faq_json_ld(items):
    return _json_ld({
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": q,
                "acceptedAnswer": {"@type": "Answer", "text": a},
            }
            for q, a in items
        ],
    })


def breadcrumb_json_ld(crumbs):
    return _json_ld({
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": idx, "name": name, "item": url}
            for idx, (name, url) in enumerate(crumbs, start=1)
        ],
    })


GOOGLE_PRODUCT_CATEGORIES = {
    "roof-details": "Hardware > Building Materials > Roofing",
    "rainwater": "Hardware > Building Materials > Gutters",
    "other-metal": "Hardware > Building Materials",
}

GOOGLE_PRODUCT_SLUG_CATEGORIES = {
    "ridge": "Hardware > Building Materials > Roof Flashings",
    "valley": "Hardware > Building Materials > Roof Flashings",
    "verge": "Hardware > Building Materials > Roof Flashings",
    "eaves": "Hardware > Building Materials > Roof Flashings",
    "parapet": "Hardware > Building Materials > Roof Flashings",
    "gutter": "Hardware > Building Materials > Gutters",
    "gutter-end": "Hardware > Building Materials > Gutter Accessories",
    "gutter-bracket": "Hardware > Building Materials > Gutter Accessories",
    "gutter-corner": "Hardware > Building Materials > Gutter Accessories",
    "funnel": "Hardware > Building Materials > Gutter Accessories",
    "elbow": "Hardware > Building Materials > Gutter Accessories",
    "pipe-bracket": "Hardware > Building Materials > Gutter Accessories",
}


def product_json_ld(item, lang, image_url, canonical_url, category_slug=None):
    data = {
        "@context": "https://schema.org",
        "@type": "Product",
        "name": item["name"],
        "description": (item["description"] or item["name"])[:300],
        "url": canonical_url,
        "brand": {"@type": "Brand", "name": "LIMONA"},
    }
    if item.get("slug"):
        data["sku"] = item["slug"]
    google_category = (
        GOOGLE_PRODUCT_SLUG_CATEGORIES.get(item.get("slug"))
        or GOOGLE_PRODUCT_CATEGORIES.get(category_slug)
    )
    if google_category:
        data["category"] = google_category
    if image_url:
        data["image"] = image_url
    if item["material"]:
        data["material"] = item["material"]
    price = item["price_per_meter"] if item["price_per_meter"] is not None else item["price_per_piece"]
    if price is not None:
        data["offers"] = {
            "@type": "Offer",
            "url": canonical_url,
            "priceCurrency": "GEL",
            "price": str(price),
            "itemCondition": "https://schema.org/NewCondition",
            "availability": "https://schema.org/InStock",
            "seller": {"@id": public_url("/") + "#workshop"},
            "hasMerchantReturnPolicy": {
                "@type": "MerchantReturnPolicy",
                "applicableCountry": "GE",
                "returnPolicyCategory": "https://schema.org/MerchantReturnNotPermitted",
            },
            "shippingDetails": {
                "@type": "OfferShippingDetails",
                "shippingRate": {
                    "@type": "MonetaryAmount",
                    "value": "0",
                    "currency": "GEL",
                },
                "shippingDestination": {
                    "@type": "DefinedRegion",
                    "addressCountry": "GE",
                },
                "deliveryTime": {
                    "@type": "ShippingDeliveryTime",
                    "handlingTime": {
                        "@type": "QuantitativeValue",
                        "minValue": 1,
                        "maxValue": 5,
                        "unitCode": "DAY",
                    },
                    "transitTime": {
                        "@type": "QuantitativeValue",
                        "minValue": 0,
                        "maxValue": 2,
                        "unitCode": "DAY",
                    },
                },
            },
        }
    return _json_ld(data)


def page(request, lang, template, suffix="", title=None, description=None, **extra):
    copy = COPY[lang]
    path = catalogue_path(lang, suffix)
    default_og_image = public_url("/static/images/logo.jpg")
    og_image = extra.pop("og_image", default_og_image)
    og_type = extra.pop("og_type", "website")
    json_ld_blocks = extra.pop("json_ld_blocks", [])
    context = {"language": lang, "copy": copy, "canonical": public_url(path),
               "title": title or copy["title"], "description": description or copy.get("meta_description") or copy["intro"],
               "og_image": og_image, "og_type": og_type, "json_ld_blocks": json_ld_blocks,
               "alternates": [{"lang": code, "path": catalogue_path(code, suffix),
                               "url": public_url(catalogue_path(code, suffix)), "label": label}
                              for code, label in (("ka", "ქართული"), ("ru", "Русский"), ("en", "English"))],
               "default_url": public_url(catalogue_path("ka", suffix)),
               "business_url": public_url("/"),
               "home_url": HOME_PATHS[lang], "products_url": catalogue_path(lang, "products/"),
               "roof_builder_url": catalogue_path(lang, "roof-builder/"),
               "roof_builder_label": {"ka": "სახურავის 3D აწყობა", "ru": "3D-конфигуратор", "en": "3D roof builder"}[lang],
               "tech_label": {"ka": "ტექნიკური ვიზუალი", "ru": "Техническая модель", "en": "Technical preview"}[lang],
               "calculator_url": catalogue_path(lang, "calculator/"),
               "calculator_label": {"ka": "ფასის გამოთვლა", "ru": "Расчёт цены", "en": "Calculate price"}[lang],
               "material_label": {"ka": "მასალის შერჩევა", "ru": "Выбрать материал", "en": "Select material"}[lang],
               "quote_url": catalogue_path(lang, "quote/"), "quote_label": {"ka": "ფასის მოთხოვნა", "ru": "Запрос стоимости", "en": "Request a quote"}[lang],
               "contact_url": HOME_PATHS[lang] + "#contact", "facebook_url": FACEBOOK_URL, "phone": PHONE, "maps_url": MAPS_URL,
               "indexable": settings.PUBLIC_INDEXING_ENABLED and not request.GET,
               "analytics_enabled": settings.PUBLIC_ANALYTICS_ENABLED and not settings.LIMONA_DEV_MODE,
               "analytics_page": "home" if not suffix else "catalogue" if suffix == "products/" else "product" if suffix.startswith("products/") else "quote",
               **extra}
    with override(lang):
        response = render(request, template, context)
    response.headers["Content-Language"] = lang
    response.headers["X-Robots-Tag"] = "index, follow" if context["indexable"] else "noindex, follow"
    return response


CATEGORY_COPY = {
    "ka": {"category_heading": "პროდუქციის კატეგორიები", "gallery_heading": "პროდუქტის ფოტოები", "category_intro": "დაათვალიერეთ კატეგორიის ნაწარმი. ზომები, მასალა და ფასები დააზუსტეთ საწარმოსთან."},
    "ru": {"category_heading": "Категории продукции", "gallery_heading": "Фотографии изделия", "category_intro": "Посмотрите изделия этой категории. Уточните размеры, материал и цены у производителя."},
    "en": {"category_heading": "Product categories", "gallery_heading": "Product photos", "category_intro": "Explore components in this category. Confirm dimensions, materials and prices with the workshop."},
}
for lang, category_copy in CATEGORY_COPY.items():
    COPY[lang].update(category_copy)

POLICY_COPY = {
    "ka": {
        "policy_heading": "მიწოდება და დაბრუნება",
        "policy_text": "თბილისში საწარმოდან გატანა უფასოა (დავით გურამიშვილის გამზირი 188 ე). მიტანა საქართველოში ხორციელდება წინასწარი შეთანხმებით. სტანდარტული დამზადების ვადაა 1–5 სამუშაო დღე. ინდივიდუალური ზომით დამზადებული ნაწარმი დაბრუნებას არ ექვემდებარება (ქარხნული წუნის გარდა).",
    },
    "ru": {
        "policy_heading": "Доставка и возврат",
        "policy_text": "Самовывоз из цеха в Тбилиси бесплатный (проспект Давида Гурамишвили, 188 Е). Доставка по Грузии — по предварительному согласованию. Стандартный срок изготовления — 1–5 рабочих дней. Изделия по индивидуальным размерам возврату не подлежат (кроме производственного брака).",
    },
    "en": {
        "policy_heading": "Delivery & returns",
        "policy_text": "Workshop pickup in Tbilisi is free (188 E David Guramishvili Avenue). Delivery across Georgia is available by prior arrangement. Standard lead time is 1–5 business days. Custom-made components manufactured to your dimensions are non-returnable (except in case of a manufacturing defect).",
    },
}
for lang, policy_copy in POLICY_COPY.items():
    COPY[lang].update(policy_copy)


CATEGORY_DESCRIPTIONS = {
    "roof-details": {
        "ka": "სახურავის კეხის, კანტების, შიდა კუთხეებისა და სხვა თუნუქის დეტალების კატალოგი. კონკრეტული ნაწარმის ფორმა და ზომები სახურავის კონსტრუქციის მიხედვით შეათანხმეთ საწარმოსთან.",
        "ru": "Каталог кровельных коньков, планок, ендов и других деталей из листового металла. Форму и размеры конкретного изделия согласуйте с учётом конструкции кровли.",
        "en": "Explore roof ridge flashings, edge trims, valley flashings and other sheet metal components. Confirm the shape and dimensions of each available product for your roof.",
    },
    "rainwater": {
        "ka": "წყალსაწრეტი სისტემების დეტალები — საწვიმარი ღარები, ჩამოსაშვები მილები და მათი შემაერთებელი ნაწარმი. შეამოწმეთ კატალოგში არსებული პროდუქცია და დააზუსტეთ საჭირო ზომები.",
        "ru": "Элементы водосточной системы: жёлоба, трубы и соединительные детали. Проверьте доступные изделия в каталоге и уточните нужные размеры.",
        "en": "Rainwater drainage components, including gutters, downpipes and fittings. Check the available catalogue products and confirm the dimensions you need.",
    },
    "other-metal": {
        "ka": "სხვადასხვა დანიშნულების თუნუქის დეტალები, მათ შორის რაფებისა და დამფარავი ელემენტების ტიპები. კონკრეტული ნაწარმისა და ინდივიდუალური ფორმის დამზადების შესაძლებლობა დააზუსტეთ საწარმოსთან.",
        "ru": "Детали из листового металла различного назначения, включая типы отливов и защитных элементов. Уточните наличие изделий и возможность изготовления по индивидуальному эскизу.",
        "en": "Sheet metal components for different applications, including types of sills and protective covers. Confirm available products and custom fabrication feasibility with the workshop.",
    },
}


def public_categories(lang):
    if settings.LIMONA_DEV_MODE:
        return []
    return [{"slug": c.slug, "name": getattr(c, "name_" + lang), "url": catalogue_path(lang, "categories/" + c.slug + "/")}
            for c in CatalogueCategory.objects.filter(active=True, catalogueproduct__published=True).distinct()]


@require_safe
def home(request, lang="ka"):
    featured = [] if settings.LIMONA_DEV_MODE else [card(p, lang) for p in products().order_by("-featured", "position", "id")[:6]]
    return page(request, lang, "public/home.html", cards=featured, category_links=public_categories(lang),
                indexable=settings.PUBLIC_INDEXING_ENABLED, json_ld_blocks=[faq_json_ld(COPY[lang]["faq"])])


@require_safe
def catalogue(request, lang="ka"):
    q = request.GET.get("q", "").strip()[:100]
    category = request.GET.get("category", "")[:50]
    qs = products()
    if q:
        qs = qs.filter(**{"name_" + lang + "__icontains": q})
    if category:
        qs = qs.filter(category__slug=category)
    if settings.LIMONA_DEV_MODE:
        categories, qs = [], []
    else:
        categories = [{"slug": c.slug, "name": getattr(c, "name_" + lang)}
                      for c in CatalogueCategory.objects.filter(active=True)]
    pagination = Paginator(qs, 18).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return page(request, lang, "public/catalogue.html", "products/",
                title=COPY[lang]["catalog_title"], description=COPY[lang]["catalog_description"], cards=[card(p, lang) for p in pagination],
                categories=categories, category_links=public_categories(lang), selected=category, query=q, pagination=pagination,
                indexable=settings.PUBLIC_INDEXING_ENABLED and not request.GET and bool(pagination.paginator.count),
                querystring=params.urlencode())


def _truncate_meta(text, limit=155):
    text = " ".join((text or "").split())
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(" ,.;:—-")
    return (cut + "…") if cut else text[:limit]


@require_safe
def category_page(request, slug, lang="ka"):
    if settings.LIMONA_DEV_MODE:
        raise Http404
    category = get_object_or_404(CatalogueCategory.objects.filter(active=True, catalogueproduct__published=True).distinct(), slug=slug)
    name = getattr(category, "name_" + lang)
    description = getattr(category, "description_" + lang).strip() or CATEGORY_DESCRIPTIONS.get(slug, {}).get(lang) or COPY[lang]["category_intro"]
    pagination = Paginator(products().filter(category=category), 18).get_page(request.GET.get("page"))
    suffix = "categories/" + slug + "/"
    crumbs = [
        (COPY[lang]["nav_home"], public_url(HOME_PATHS[lang])),
        (COPY[lang]["nav_products"], public_url(catalogue_path(lang, "products/"))),
        (name, public_url(catalogue_path(lang, suffix))),
    ]
    return page(request, lang, "public/category.html", suffix,
                title=name + " | LIMONA", description=_truncate_meta(name + ". " + description),
                category_name=name, category_description=description,
                cards=[card(p,lang) for p in pagination], pagination=pagination,
                analytics_page="catalogue", category_links=public_categories(lang),
                indexable=settings.PUBLIC_INDEXING_ENABLED and not request.GET.get("page"),
                json_ld_blocks=[breadcrumb_json_ld(crumbs)])


@require_safe
def product(request, slug, lang="ka"):
    p = get_object_or_404(products(), slug=slug)
    item = card(p, lang)
    gallery = [{"url": "/gallery-photo/" + str(photo.pk) + "/", "alt": getattr(photo, "alt_" + lang) or item["name"]}
               for photo in p.gallery.defer("photo_data").all()[:12]]
    gallery = [photo for photo in gallery if photo["url"] != item["image"]]
    suffix = "products/" + p.slug + "/"
    canonical_url = public_url(catalogue_path(lang, suffix))
    og_image = public_url(item["image"]) if item["image"].startswith("/") else (item["image"] or public_url("/static/images/logo.jpg"))
    crumbs = [
        (COPY[lang]["nav_home"], public_url(HOME_PATHS[lang])),
        (COPY[lang]["nav_products"], public_url(catalogue_path(lang, "products/"))),
        (item["category"], public_url(item["category_url"])),
        (item["name"], canonical_url),
    ]
    return page(request, lang, "public/product.html", suffix,
                title=item["name"] + " | LIMONA", description=_truncate_meta(item["description"]), item=item, gallery=gallery,
                profile=p.profile, profile_dimensions=configuration(p, lang), preview_swatches=SWATCHES,
                og_image=og_image, og_type="product", indexable=settings.PUBLIC_INDEXING_ENABLED,
                json_ld_blocks=[product_json_ld(item, lang, og_image, canonical_url, p.category.slug), breadcrumb_json_ld(crumbs)])


@require_safe
def robots_txt(request):
    body = "User-agent: *\nDisallow: /\n"
    if settings.PUBLIC_INDEXING_ENABLED:
        body = (
            "User-agent: *\nAllow: /\n"
            "Disallow: /admin/\n"
            "Disallow: /staff/\n"
            "Disallow: /workshop/\n"
            "Disallow: /offer/\n"
            "Disallow: /calculator-contact/\n"
            "Disallow: /survey/\n"
            "Disallow: /analytics/\n"
            "Disallow: /mcp\n"
            "Disallow: /mcp/\n"
            "Sitemap: " + public_url("/sitemap.xml") + "\n"
        )
    return HttpResponse(body, content_type="text/plain")


@require_safe
def sitemap_xml(request):
    root = Element("urlset", {
        "xmlns": "http://www.sitemaps.org/schemas/sitemap/0.9",
        "xmlns:xhtml": "http://www.w3.org/1999/xhtml",
    })
    if settings.PUBLIC_INDEXING_ENABLED:
        product_slugs = list(
            CatalogueProduct.objects.filter(published=True, category__active=True)
            .order_by()
            .values_list("slug", flat=True)
        )
        suffixes = [""] + (["products/", "roof-builder/"] if product_slugs else [])
        suffixes += ["products/" + slug + "/" for slug in product_slugs]
        suffixes += ["categories/" + slug + "/" for slug in CatalogueCategory.objects.filter(active=True, catalogueproduct__published=True).order_by().values_list("slug", flat=True).distinct()]
        for suffix in suffixes:
            for lang in HOME_PATHS:
                url_el = SubElement(root, "url")
                SubElement(url_el, "loc").text = public_url(catalogue_path(lang, suffix))
                for alt_lang in HOME_PATHS:
                    SubElement(url_el, "xhtml:link", {
                        "rel": "alternate",
                        "hreflang": alt_lang,
                        "href": public_url(catalogue_path(alt_lang, suffix)),
                    })
                SubElement(url_el, "xhtml:link", {
                    "rel": "alternate",
                    "hreflang": "x-default",
                    "href": public_url(catalogue_path("ka", suffix)),
                })
    return HttpResponse(tostring(root, encoding="utf-8", xml_declaration=True), content_type="application/xml")


class PublicIndexingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if "noindex" in response.headers.get("X-Robots-Tag", "").lower():
            return response
        if settings.PUBLIC_INDEXING_ENABLED and 300 <= response.status_code < 400:
            return response
        if response.get("Content-Type", "").startswith("text/html") and (
            not settings.PUBLIC_INDEXING_ENABLED or response.status_code != 200 or not response.has_header("X-Robots-Tag")
        ):
            response.headers["X-Robots-Tag"] = "noindex, follow"
        return response


@require_safe
def photo(request, slug):
    if settings.LIMONA_DEV_MODE:
        raise Http404
    item = get_object_or_404(CatalogueProduct.objects.filter(published=True, category__active=True).only("photo_data"), slug=slug)
    if not item.photo_data:
        raise Http404
    data = bytes(item.photo_data)
    etag = quote_etag(hashlib.sha256(data).hexdigest())
    response = HttpResponseNotModified() if request.headers.get("If-None-Match") == etag else HttpResponse(data, content_type="image/jpeg")
    response["ETag"] = etag
    response["Cache-Control"] = "public, max-age=86400, stale-while-revalidate=604800"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@require_safe
def gallery_photo(request, photo_id):
    if settings.LIMONA_DEV_MODE:
        raise Http404
    item = get_object_or_404(CataloguePhoto.objects.filter(product__published=True, product__category__active=True).only("photo_data"), pk=photo_id)
    if not item.photo_data:
        raise Http404
    data = bytes(item.photo_data)
    etag = quote_etag(hashlib.sha256(data).hexdigest())
    response = HttpResponseNotModified() if request.headers.get("If-None-Match") == etag else HttpResponse(data, content_type="image/jpeg")
    response["ETag"] = etag
    response["Cache-Control"] = "public, max-age=86400, stale-while-revalidate=604800"
    response["X-Content-Type-Options"] = "nosniff"
    return response
