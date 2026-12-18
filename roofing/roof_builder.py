"""Interactive roof estimate; prices are read from the published catalogue."""
from django.conf import settings
from django.views.decorators.http import require_safe

from store.sheets import SWATCHES
from .public_seo import page, products, catalogue_path

LANG = {"ka": 0, "ru": 1, "en": 2}
TEXT = {
    "title": ("სახურავის 3D კონფიგურატორი", "3D-конфигуратор кровли", "3D roof configurator"),
    "intro": ("აირჩიეთ სახურავის ფორმა, მიუთითეთ სახლის ზომები და შეარჩიეთ დეტალები. მოდელი და საორიენტაციო ფასი განახლდება ავტომატურად.", "Выберите форму кровли, задайте размеры дома и подберите детали. Модель и ориентировочная стоимость обновляются автоматически.", "Choose a roof shape, enter your house dimensions and select components. The model and indicative estimate update automatically."),
    "shape": ("სახურავის ტიპი", "Тип кровли", "Roof type"),
    "shed": ("ერთფერდა", "Односкатная", "Shed"),
    "gable": ("ორფერდა", "Двускатная", "Gable"),
    "hip": ("ოთხფერდა", "Вальмовая", "Hip"),
    "cross": ("ჯვარედინი", "Крестообразная", "Cross gable"),
    "length": ("სახლის სიგრძე", "Длина дома", "House length"),
    "width": ("სახლის სიგანე", "Ширина дома", "House width"),
    "height": ("კედლის სიმაღლე", "Высота стен", "Wall height"),
    "pitch": ("დახრის კუთხე", "Уклон", "Roof pitch"),
    "overhang": ("გადმოშვება", "Свес", "Overhang"),
    "wingWidth": ("მიშენების სიგანე", "Ширина пристройки", "Wing width"),
    "wingLength": ("მიშენების სიგრძე", "Длина пристройки", "Wing extension"),
    "geometry": ("სახლის პარამეტრები", "Размеры дома", "House dimensions"),
    "parts": ("სახურავის დეტალები", "Элементы кровли", "Roof components"),
    "roof_colour": ("სახურავის ფერი", "Цвет кровли", "Roof colour"),
    "parts_colour": ("ყველა დეტალის ფერი", "Цвет всех деталей", "Colour of all components"),
    "colour": ("ფერი", "Цвет", "Colour"),
    "material": ("მასალა", "Материал", "Material"),
    "thickness": ("სისქე", "Толщина", "Thickness"),
    "qty": ("რაოდენობა", "Количество", "Quantity"),
    "unit": ("ერთეულის ფასი", "Цена за единицу", "Unit price"),
    "total": ("საორიენტაციო ჯამი", "Ориентировочный итог", "Estimated total"),
    "negotiable": ("შეთანხმებით", "По запросу", "On request"),
    "m": ("მ", "м", "m"),
    "piece": ("ც", "шт", "pc"),
    "mm": ("მმ", "мм", "mm"),
    "reset": ("საწყისი ხედი", "Сброс вида", "Reset view"),
    "measure_reset": ("ავტომატური რაოდენობები", "Автоматические количества", "Reset quantities"),
    "orbit": ("დაატრიალეთ თითით ან მაუსით", "Вращайте пальцем или мышью", "Drag to rotate"),
    "copy": ("პარამეტრების კოპირება", "Копировать параметры", "Copy specifications"),
    "copied": ("დაკოპირებულია", "Скопировано", "Copied"),
    "quote": ("ზუსტი ფასის მოთხოვნა", "Запросить точную цену", "Request an exact quote"),
    "note": ("ეს არის ვიზუალური მოდელი და საწყისი ხარჯთაღრიცხვა, არა სამუშაო ნახაზი. ავტომატური რაოდენობები საორიენტაციოა; შესაძლებელია მათი შეცვლა. სახურავის საფარი, ნარჩენი, გადაბმის მარაგი, მიტანა და მონტაჟი არ შედის. მასალის, ფერისა და სისქის მიხედვით ფასი დასაზუსტებელია.", "Это визуальная модель и предварительная смета, а не рабочий чертёж. Автоматические количества ориентировочные и редактируемые. Покрытие кровли, отходы, нахлёсты, доставка и монтаж не включены. Цена зависит от материала, цвета и толщины.", "This is a visual model and preliminary estimate, not a construction drawing. Automatic quantities are approximate and editable. Roof covering, offcuts, overlaps, delivery and installation are excluded. Confirm prices for the material, colour and thickness."),
    "manual": ("ხელით მითითებული რაოდენობა შეიძლება ვიზუალს არ დაემთხვეს.", "Ручное количество может отличаться от показанного на модели.", "Custom quantities may differ from the illustrated placement."),
    "unplaced": ("დეტალი ითვლება, მაგრამ 3D მოდელზე არ განთავსდება.", "Деталь учитывается в смете, но не размещается на модели.", "Included in the estimate, not placed on the model."),
    "screen": ("ეკრანზე ფერი მიახლოებითია; ხელმისაწვდომობა დააზუსტეთ.", "Цвет на экране приблизительный; уточните наличие.", "Screen colours are approximate; confirm availability."),
    "zinc": ("მოთუთიებული", "Оцинкованный", "Galvanised"),
    "area": ("სახურავის ზედაპირი", "Площадь кровли", "Roof surface area"),
    "parts_count": ("შერჩეული დეტალები", "Выбранные детали", "Selected components"),
    "unpriced": ("ჯამში არ შედის შეუფასებელი დეტალები.", "Итог не включает детали без цены.", "Unpriced components are excluded from the total."),
    "no_parts": ("აირჩიეთ მინიმუმ ერთი დეტალი.", "Выберите хотя бы одну деталь.", "Select at least one component."),
    "shape_info": ("ჯვარედინი სახურავი წარმოდგენილია ერთი მართკუთხა მიშენებით.", "Крестообразная кровля показана с одной прямоугольной пристройкой.", "Cross gable uses one rectangular wing."),
}
MATERIALS = [
    ("მოთუთიებული თუნუქი", "Оцинкованная сталь", "Galvanised steel"),
    ("ფერადი თუნუქი", "Сталь с покрытием", "Coated steel"),
    ("ალუმინი", "Алюминий", "Aluminium"),
    ("უჟანგავი ლითონი", "Нержавеющая сталь", "Stainless steel"),
    ("სპილენძი", "Медь", "Copper"),
]


@require_safe
def builder(request, lang="ka"):
    i = LANG[lang]
    t = {key: vals[i] for key, vals in TEXT.items()}
    rows = [] if settings.LIMONA_DEV_MODE else [
        {"slug": p.slug, "name": getattr(p, "name_" + lang),
         "meter": str(p.price_per_meter) if p.price_per_meter is not None else None,
         "piece": str(p.price_per_piece) if p.price_per_piece is not None else None,
         "url": catalogue_path(lang, "products/" + p.slug + "/")}
        for p in products().order_by("category__position", "position", "id")
    ]
    return page(request, lang, "public/roof_builder.html", "roof-builder/",
                title=t["title"] + " | LIMONA", description=t["intro"],
                t=t, materials=[values[i] for values in MATERIALS],
                config={"products": rows, "swatches": SWATCHES, "t": t,
                        "quoteEnabled": settings.QUOTE_REQUESTS_ENABLED and not settings.LIMONA_DEV_MODE,
                        "quote": catalogue_path(lang, "quote/")},
                roof_builder=True, analytics_page="catalogue", indexable=settings.PUBLIC_INDEXING_ENABLED and not request.GET and bool(rows))
