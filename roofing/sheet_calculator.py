"""Public material selector. GET only, no quotes or prices are saved here."""
from decimal import Decimal
from urllib.parse import urlencode

from django.conf import settings
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_safe

from store.configurator import KEYS, PROFILES
from store.sheets import CATALOGUE, DEFAULT_SHEET, fabrication_rate, limits, parse_selection, profiles, stock_lengths
from .public_seo import catalogue_path, page, products


LABELS = {
    "title": ("დეტალის ფასის გამოთვლა", "Расчёт стоимости детали", "Component price calculator"),
    "intro": ("აირჩიეთ მასალა და მიუთითეთ ერთი დეტალის ზომები.",
              "Выберите материал и укажите размеры одной детали.",
              "Choose the material and enter the dimensions of one component."),
    "material": ("თუნუქი", "Листовой металл", "Sheet metal"),
    "finish": ("ზედაპირი", "Покрытие", "Finish"),
    "gloss": ("პრიალა", "Глянцевый", "Gloss"),
    "texture": ("ხაოიანი", "Текстурный", "Textured"),
    "zinc": ("მოთუთიებული", "Оцинкованный", "Galvanised"),
    "origin": ("ნედლეულის ქვეყანა", "Страна сырья", "Raw material origin"),
    "cn": ("ჩინეთი", "Китай", "China"),
    "kr": ("სამხრეთ კორეა", "Южная Корея", "South Korea"),
    "thickness": ("სისქე", "Толщина", "Thickness"),
    "stock": ("ფურცლის სიგანე", "Ширина листа", "Sheet width"),
    "colour": ("ფერი", "Цвет", "Colour"),
    "sample": ("ეკრანზე ფერი მიახლოებითია.", "Цвет на экране приблизительный.", "Screen colours are approximate."),
    "component": ("დეტალის ზომები", "Размеры детали", "Component dimensions"),
    "shape": ("ფორმა", "Профиль", "Profile"),
    "blank": ("გაშლილი სიგანე", "Ширина развёртки", "Unfolded width"),
    "length": ("სიგრძე", "Длина", "Length"),
    "quantity": ("რაოდენობა", "Количество", "Quantity"),
    "estimate": ("სავარაუდო ჯამი", "Ориентировочная сумма", "Estimated total"),
    "unit": ("ერთი დეტალი", "За деталь", "Per component"),
    "metal": ("მასალა", "Материал", "Material"),
    "work": ("დამზადება", "Изготовление", "Fabrication"),
    "cuts": ("ფურცლის დაჭრა", "Раскрой листа", "Cutting plan"),
    "strips": ("ზოლები სიგანეზე", "Полос по ширине", "Strips across"),
    "trim": ("ნარჩენი სრული ჭრისას", "Обрезок при полном раскрое", "Trim after all strips"),
    "sheets": ("საჭირო ფურცლები", "Требуется листов", "Sheets required"),
    "whole": ("სრული ფურცლების შეძენისას ჯამი", "Итого при покупке целых листов", "Total if buying full sheets"),
    "rule": ("ფასი დათვლილია გამოყენებული ფართობით, თუ ნარჩენს სხვა დეტალისთვის გამოვიყენებთ. სიგანე გვერდების ჯამია. ნაკეცების მარაგი, მიტანა და მონტაჟი არ შედის.",
             "Расчёт по площади детали предполагает повторное использование остатков. Ширина равна сумме сторон. Припуски на гибку, доставка и монтаж не учтены.",
             "Pricing uses the area cut, assuming reusable offcuts. Width is the sum of the sides. Bend allowances, delivery and installation are excluded."),
    "notice": ("დამზადების ტარიფი სავარაუდოა. ფასს, ფერსა და წარმოების შესაძლებლობას ხელოსანი დაგიდასტურებთ.",
               "Ставка за изготовление предварительная. Мастер подтвердит цену, цвет и возможность изготовления.",
               "Fabrication is an estimate. The workshop will confirm the price, colour and feasibility."),
    "manual": ("ამ დეტალის ფასს ხელოსანი დააზუსტებს. შეარჩიეთ მასალა და რაოდენობა.",
               "Цену этой детали рассчитает мастер. Выберите материал и количество.",
               "The workshop will price this component. Select the material and quantity."),
    "no_fit": ("გაშლილი სიგანე ფურცლის სიგანეს აღემატება.", "Развёртка шире листа.", "The blank is wider than the sheet."),
    "invalid": ("შეამოწმეთ მასალა, ზომები და რაოდენობა.", "Проверьте материал, размеры и количество.", "Check the material, dimensions and quantity."),
    "calculate": ("გამოთვლა", "Рассчитать", "Calculate"),
    "request": ("ზუსტი ფასის მოთხოვნა", "Запросить точную цену", "Request an exact price"),
    "mm": ("მმ", "мм", "mm"), "m": ("მ", "м", "m"),
    "summary": ("არჩეული პარამეტრები", "Выбранные параметры", "Selected specifications"),
    "example": ("საწყისი ზომები მაგალითია. ჩაწერეთ თქვენი ზომები მილიმეტრებში.",
                "Начальные размеры даны для примера. Введите свои размеры в миллиметрах.",
                "Starting dimensions are examples. Enter your measurements in millimetres."),
}
LANG_INDEX = {"ka": 0, "ru": 1, "en": 2}


def labels(lang):
    return {k: values[LANG_INDEX[lang]] for k, values in LABELS.items()}


def quote_initial(params, product, lang):
    """Prefill editable specs only. Never accept a client-supplied monetary value."""
    if "sheet" not in params:
        return {}
    try:
        choice = parse_selection(params, product)
    except ValueError:
        return {}
    t = labels(lang)
    sheet = choice.sheet
    initial = {
        "quantity": choice.quantity,
        "material": f"{t['material']} · {t[sheet['finish']]} · {sheet['width']} {t['mm']} · {t[sheet['origin']]}",
        "thickness": f"{sheet['thickness']} {t['mm']}",
        "color": "RAL " + sheet["ral"] if sheet["ral"] != "-" else "",
    }
    if product and product.profile:
        initial.update({"dim_" + k: v for k, v in choice.dimensions.items()})
    elif choice.profile:
        name = PROFILES[choice.profile][LANG_INDEX[lang]]
        fields = [f"{t['length'] if k == 'length' else k.upper()} {v}" for k, v in choice.dimensions.items()]
        initial["dimensions"] = f"{name} · " + " / ".join(fields) + " " + t["mm"]
    return initial


@require_safe
def calculator(request, lang="ka", slug=None):
    product = get_object_or_404(products(), slug=slug) if slug else None
    suffix = (slug + "/") if slug else ""
    t = labels(lang)
    choices = profiles(product)
    bounds = limits(product)
    profile = choices[0] if choices else ""
    dims = {"a": 165, "b": 165, "c": 50, "length": 3000}
    if profile == "flat":
        dims["a"] = 312 if slug in ("pipe", "gutter") else 330
    for key, (low, high) in bounds.items():
        dims[key] = max(low, min(high, dims[key]))
    # A link from a product profile can carry measurements without a sheet.
    args = {"sheet": DEFAULT_SHEET, "profile": profile, "quantity": "1",
            **{k: str(v) for k, v in dims.items()}}
    for key in args:
        if key in request.GET:
            args[key] = request.GET[key]
    lengths = stock_lengths(slug)
    if lengths and args["length"] not in map(str, lengths):
        args["length"] = str(lengths[0])
    quote_path = catalogue_path(lang, "quote/" + suffix)
    selection = error = result = quote_link = None
    try:
        selection = parse_selection(args, product)
    except ValueError as exc:
        error = t["no_fit"] if str(exc) == "width" else t["invalid"]
    else:
        result = selection.estimate()
        quote_link = quote_path + "?" + urlencode({
            "sheet": args["sheet"], "quantity": selection.quantity,
            "profile": selection.profile, **selection.dimensions,
        })

    def sheet_option(key, row):
        colour = "" if row["ral"] == "-" else " RAL " + row["ral"]
        caption = (f"{t[row['finish']]}{colour} · {row['thickness']} × {row['width']} "
                   f"{t['mm']} · {t[row['origin']]} · {row['rate'] / 100:.2f} ₾/{t['m']}²")
        return (key, caption)

    fields = [{"key": key, "value": args[key], "min": low, "max": high}
              for key, (low, high) in bounds.items()]
    return page(
        request, lang, "public/sheet_calculator.html", "calculator/" + suffix,
        title=t["title"] + " | LIMONA", description=t["intro"], indexable=False,
        analytics_page="catalogue", t=t, product_name=getattr(product, "name_" + lang, ""),
        choices=[(k, PROFILES[k][LANG_INDEX[lang]]) for k in choices],
        lengths=lengths, fields=fields, calc_slug=slug or "", args=args, selection=selection, error=error, result=result,
        variants=[sheet_option(k, v) for k, v in CATALOGUE.items()],
        config={"catalogue": CATALOGUE, "keys": KEYS, "labels": t, "rate": fabrication_rate(),
                "quote": quote_path, "default": DEFAULT_SHEET},
        labour=Decimal(fabrication_rate()) / 100, quote_link=quote_link,
        quote_enabled=settings.QUOTE_REQUESTS_ENABLED and not settings.LIMONA_DEV_MODE,
    )
