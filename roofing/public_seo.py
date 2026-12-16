"""Localized public entry points. Only reviewed translations are indexable."""
from xml.etree.ElementTree import Element, SubElement, tostring

from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_safe

HOME_PATHS = {"ka": "/", "ru": "/ru/"}
FACEBOOK_URL = "https://www.facebook.com/VakhoRoof"
COPY = {
    "ka": {
        "brand": "ლიმონა",
        "title": "ლიმონა (LIMONA) | სახურავის აქსესუარების წარმოება",
        "description": "ლიმონა — სახურავის აქსესუარების წარმოება. დაგვიკავშირდით პროდუქციისა და შეკვეთის პირობების გასარკვევად.",
        "heading": "სახურავის აქსესუარების წარმოება",
        "intro": "სახურავის აქსესუარები პირდაპირ მწარმოებლისგან. მოგვწერეთ და ერთად დავაზუსტოთ თქვენთვის საჭირო პროდუქცია.",
        "contact": "დაგვიკავშირდით Facebook-ზე",
        "section": "შეკვეთის შესახებ",
        "details": "მოგვაწოდეთ სასურველი დეტალის აღწერა, ზომები და რაოდენობა. პროდუქციის ხელმისაწვდომობასა და ფასს საწარმოსთან დააზუსტებთ.",
        "nav_label": "ენის არჩევა",
    },
    "ru": {
        "brand": "Лимона",
        "title": "Лимона (LIMONA) | Производство кровельных аксессуаров",
        "description": "Лимона — производство кровельных аксессуаров. Свяжитесь с нами, чтобы уточнить ассортимент и условия заказа.",
        "heading": "Производство кровельных аксессуаров",
        "intro": "Кровельные аксессуары напрямую от производителя. Напишите нам, чтобы уточнить, какие изделия вам нужны.",
        "contact": "Связаться через Facebook",
        "section": "Как сделать заказ",
        "details": "Сообщите, какая деталь вам нужна, её размеры и количество. Наличие и стоимость уточняйте у производителя.",
        "nav_label": "Выбор языка",
    },
}


def public_url(path):
    return settings.PUBLIC_ORIGIN.rstrip("/") + path


@require_safe
def home(request):
    language = "ru" if request.path_info == "/ru/" else "ka"
    response = render(request, "public/home.html", {
        "language": language,
        "copy": COPY[language],
        "canonical": public_url(HOME_PATHS[language]),
        "ka_url": public_url("/"),
        "ru_url": public_url("/ru/"),
        "facebook_url": FACEBOOK_URL,
        "indexable": settings.PUBLIC_INDEXING_ENABLED,
    })
    response.headers["Content-Language"] = language
    return response


@require_safe
def robots_txt(request):
    if not settings.PUBLIC_INDEXING_ENABLED:
        return HttpResponse("User-agent: *\nDisallow: /\n", content_type="text/plain")
    return HttpResponse(
        "User-agent: *\nAllow: /\nDisallow: /admin/\n"
        + f"Sitemap: {public_url('/sitemap.xml')}\n",
        content_type="text/plain",
    )


@require_safe
def sitemap_xml(request):
    root = Element("urlset", {"xmlns": "http://www.sitemaps.org/schemas/sitemap/0.9"})
    if settings.PUBLIC_INDEXING_ENABLED:
        for path in HOME_PATHS.values():
            SubElement(SubElement(root, "url"), "loc").text = public_url(path)
    return HttpResponse(tostring(root, encoding="utf-8", xml_declaration=True),
                        content_type="application/xml")


class PublicIndexingMiddleware:
    """Never index unfinished translations, private routes, or preview HTML."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if response.get("Content-Type", "").startswith("text/html"):
            reviewed = request.path_info in HOME_PATHS.values() and response.status_code == 200
            if not settings.PUBLIC_INDEXING_ENABLED or not reviewed:
                response.headers["X-Robots-Tag"] = "noindex, follow"
        return response
