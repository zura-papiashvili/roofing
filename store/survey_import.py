"""Create reviewable catalogue drafts from explicitly selected survey answers."""
from django.db import transaction
from decimal import Decimal, InvalidOperation
from .models import CatalogueCategory, CatalogueProduct

CATEGORIES = (
    ("roof-details", "სახურავის დეტალები", "Кровельные элементы", "Roofing components"),
    ("rainwater", "წყალსაწრეტი სისტემა", "Водосточная система", "Rainwater drainage"),
    ("other-metal", "სხვა ლითონის ნაწარმი", "Другие металлические изделия", "Other metal components"),
)
ITEMS = {
    "ridge": (0, "სახურავის კეხი", "Конёк кровли", "Roof ridge flashing"),
    "ridge_end": (0, "კეხის დამხშობი", "Заглушка конька", "Ridge end cap"),
    "valley": (0, "შიდა კუთხე (ენდოვა)", "Ендова", "Valley flashing"),
    "verge": (0, "გვერდითი კანტი", "Торцевая планка", "Verge flashing"),
    "eaves": (0, "კარნიზის კანტი", "Карнизная планка", "Eaves flashing"),
    "wall": (0, "კედელთან მისაერთებელი კანტი", "Планка примыкания", "Wall abutment flashing"),
    "parapet": (0, "პარაპეტის გადახურვა", "Крышка парапета", "Parapet coping"),
    "gutter": (1, "წყლის ღარი", "Водосточный жёлоб", "Rain gutter"),
    "pipe": (1, "ჩამოსაშვები მილი", "Водосточная труба", "Downpipe"),
    "elbow": (1, "მილის მუხლი", "Колено трубы", "Downpipe elbow"),
    "funnel": (1, "წყლის შემკრები ძაბრი", "Водосточная воронка", "Gutter outlet"),
    "gutter_end": (1, "ღარის დამხშობი", "Заглушка жёлоба", "Gutter end cap"),
    "gutter_bracket": (1, "ღარის სამაგრი", "Кронштейн жёлоба", "Gutter bracket"),
    "gutter_corner": (1, "ღარის კუთხე", "Угол жёлоба", "Gutter corner"),
    "pipe_bracket": (1, "მილის სამაგრი", "Хомут трубы", "Downpipe bracket"),
    "chimney_cap": (2, "საკვამურის ქუდი", "Колпак дымохода", "Chimney cap"),
    "chimney_flashing": (2, "საკვამურის შემოსაკრავი", "Обрамление дымохода", "Chimney flashing"),
    "window_sill": (2, "ფანჯრის გარე რაფა", "Оконный отлив", "Exterior window sill"),
    "vent_cap": (2, "ვენტილაციის ქუდი", "Вентиляционный колпак", "Vent cap"),
    "custom": (2, "არასტანდარტული დეტალები შეკვეთით", "Нестандартные детали на заказ", "Custom metal components"),
}

@transaction.atomic
def import_survey_drafts(survey, copy_prices=False):
    """Never overwrite products, publish drafts or infer pricing units/specs."""
    if not survey.submitted_at:
        return 0, 0
    created = skipped = 0
    for entry in survey.answers.get("products", []):
        key = entry.get("key")
        if key not in ITEMS:
            skipped += 1
            continue
        category_index, ka, ru, en = ITEMS[key]
        slug, cat_ka, cat_ru, cat_en = CATEGORIES[category_index]
        product_slug = key.replace("_", "-")
        if CatalogueProduct.objects.filter(slug=product_slug).exists():
            skipped += 1
            continue
        category, _ = CatalogueCategory.objects.get_or_create(
            slug=slug, defaults={"name_ka": cat_ka, "name_ru": cat_ru, "name_en": cat_en, "position": category_index}
        )
        prices = {}
        if copy_prices:
            for unit in ("meter","piece"):
                raw = entry.get(unit,"")
                if raw in ("",None):
                    continue
                try:
                    value = Decimal(str(raw))
                    if value.is_finite() and 0 <= value <= Decimal("99999999.99") and value.as_tuple().exponent >= -2:
                        prices["price_per_"+unit] = value
                except (InvalidOperation,ValueError):
                    continue
        _, added = CatalogueProduct.objects.get_or_create(
            slug=product_slug,
            defaults={"category": category, "name_ka": ka, "name_ru": ru, "name_en": en,
                      "description_ka": "", "description_ru": "", "description_en": "",
                      "published": False, "featured": False, "position": created, **prices},
        )
        if added:
            created += 1
        else:
            skipped += 1
    return created, skipped
