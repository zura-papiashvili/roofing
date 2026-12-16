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

DESCRIPTIONS = {
  "ridge": [
    "სახურავის ფერდების ზედა შეერთების დასაფარი დეტალი. ფორმა და ფრთების სიგანე შეათანხმეთ სახურავის დახრის მიხედვით.",
    "Деталь для закрытия верхнего стыка скатов кровли. Форму и ширину полок согласуют с учётом уклона.",
    "Flashing for the upper joint between roof slopes. Confirm the profile and leg widths to suit the roof pitch."
  ],
  "ridge_end": [
    "კეხის ღია ბოლოს დასახური დეტალი. ზომები უნდა შეესაბამებოდეს კეხის პროფილს.",
    "Деталь для закрытия открытого торца конька. Размеры должны соответствовать его профилю.",
    "A closure for the open end of a ridge flashing. Match its dimensions to the ridge profile."
  ],
  "valley": [
    "სახურავის შიდა კუთხის დეტალი, რომელიც წყლის გადინების მიმართულებას განსაზღვრავს. ზომები შეათანხმეთ პროექტის მიხედვით.",
    "Элемент внутреннего угла кровли для отвода воды. Размеры согласуют по проекту.",
    "Flashing at an internal roof angle that channels runoff. Confirm dimensions for the project."
  ],
  "verge": [
    "სახურავის გვერდითი კიდის დასაფარი კანტი. ფორმა და ზომები შეარჩიეთ კიდის კონსტრუქციის მიხედვით.",
    "Планка для оформления бокового края кровли. Форму и размеры подбирают по конструкции края.",
    "Flashing for the side edge of a roof. Select the profile and dimensions to match the edge construction."
  ],
  "eaves": [
    "სახურავის ქვედა კიდის კანტი. ფორმა უნდა შეესაბამებოდეს კარნიზისა და წყალსაწრეტი სისტემის მოწყობას.",
    "Планка нижнего края кровли. Профиль должен соответствовать устройству карниза и водостока.",
    "Flashing for the lower roof edge. Match its shape to the eaves and drainage arrangement."
  ],
  "wall": [
    "სახურავისა და კედლის შეერთების დასაფარი დეტალი. ფორმა განისაზღვრება შეერთების კვანძის მიხედვით.",
    "Планка для примыкания кровли к стене. Форму определяют по узлу примыкания.",
    "Flashing for a roof-to-wall junction. The profile depends on the junction detail."
  ],
  "parapet": [
    "პარაპეტის ზედა ზედაპირის დასაფარი დეტალი. მიუთითეთ კედლის სიგანე, ჩამოშვების ზომა და სიგრძე.",
    "Крышка для верхней поверхности парапета. Укажите ширину стены, высоту загиба и длину.",
    "Coping for the top of a parapet. Specify wall width, downstand dimensions and length."
  ],
  "gutter": [
    "საწვიმარი ღარი (ჟოლობი) სახურავიდან წყლის შესაგროვებლად. ზომები და ფორმა შეარჩიეთ წყალსაწრეტი სისტემის მიხედვით.",
    "Водосточный жёлоб для сбора дождевой воды с кровли. Размеры и форму подбирают по системе водостока.",
    "A rain gutter collects runoff from the roof. Select its size and shape for the drainage system."
  ],
  "pipe": [
    "საწვიმარი წყლის ჩამოსაშვები მილი. დიამეტრი ან განივკვეთი უნდა შეესაბამებოდეს წყალსაწრეტ სისტემას.",
    "Водосточная труба для отвода дождевой воды. Диаметр или сечение должны соответствовать системе.",
    "A downpipe carries rainwater away from the gutter. Match its diameter or cross-section to the drainage system."
  ],
  "elbow": [
    "მილის მიმართულების შესაცვლელი მუხლი. შეათანხმეთ მილის ზომა და მოხვევის კუთხე.",
    "Колено для изменения направления водосточной трубы. Уточните размер трубы и угол поворота.",
    "An elbow changes the direction of a downpipe. Confirm pipe size and bend angle."
  ],
  "funnel": [
    "ღარიდან წყლის მილში გადასაყვანი შემკრები ძაბრი. ზომები შეათანხმეთ ორივე დეტალის მიხედვით.",
    "Воронка для перехода воды из жёлоба в трубу. Размеры согласуют с обоими элементами.",
    "An outlet funnels water from the gutter into the downpipe. Confirm dimensions for both components."
  ],
  "gutter_end": [
    "ღარის ღია ბოლოს დასახური დეტალი. უნდა შეესაბამებოდეს ღარის ფორმასა და ზომებს.",
    "Заглушка открытого торца жёлоба. Должна соответствовать его форме и размерам.",
    "An end cap closes the open end of a gutter. Match its shape and size to the gutter."
  ],
  "gutter_bracket": [
    "ღარის დამჭერი სამაგრი. ფორმა შეარჩიეთ ღარის პროფილისა და დამაგრების ადგილის მიხედვით.",
    "Кронштейн для крепления жёлоба. Форму выбирают с учётом профиля и места крепления.",
    "A bracket supports a gutter. Select its shape for the gutter profile and mounting location."
  ],
  "gutter_corner": [
    "ღარის ორი მონაკვეთის კუთხით შესაერთებელი დეტალი. მიუთითეთ ღარის ფორმა და კუთხე.",
    "Угол для соединения двух участков жёлоба. Укажите профиль и угол соединения.",
    "A corner fitting joins two gutter sections at an angle. Specify the profile and angle."
  ],
  "pipe_bracket": [
    "ჩამოსაშვები მილის დამჭერი სამაგრი. შეათანხმეთ მილის ზომა და დამაგრების პირობები.",
    "Хомут для крепления водосточной трубы. Уточните размер трубы и условия крепления.",
    "A bracket secures a downpipe. Confirm the pipe size and mounting requirements."
  ],
  "chimney_cap": [
    "საკვამურის ზედა ნაწილის დამფარავი ქუდი. ზომები და ფორმა შეათანხმეთ საკვამურის ტიპისა და უსაფრთხოების მოთხოვნების მიხედვით.",
    "Колпак для верхней части дымохода. Размеры и форму согласуют с учётом типа дымохода и требований безопасности.",
    "A cap for the top of a chimney. Confirm dimensions and shape for the chimney type and safety requirements."
  ],
  "chimney_flashing": [
    "საკვამურისა და სახურავის შეერთების შემოსაკრავი დეტალი. ზომები განისაზღვრება სახურავის დახრისა და საკვამურის მიხედვით.",
    "Обрамление стыка дымохода и кровли. Размеры зависят от уклона кровли и дымохода.",
    "Flashing for the junction between a chimney and roof. Dimensions depend on the roof pitch and chimney."
  ],
  "window_sill": [
    "ფანჯრის გარე რაფა წყლის ფასადიდან გადასაყვანად. მიუთითეთ სიგრძე, სიგანე და კიდეების ფორმა.",
    "Наружный оконный отлив для отвода воды от фасада. Укажите длину, ширину и форму краёв.",
    "An exterior window sill directs water away from the façade. Specify length, width and edge profile."
  ],
  "vent_cap": [
    "ვენტილაციის გამოსასვლელის ქუდი. ფორმა შეათანხმეთ სისტემის ზომებისა და ჰაერის ნაკადის მოთხოვნების მიხედვით.",
    "Колпак вентиляционного выхода. Форму согласуют с размерами системы и требованиями к воздушному потоку.",
    "A cap for a ventilation outlet. Confirm the shape for the system dimensions and airflow requirements."
  ],
  "custom": [
    "ინდივიდუალური ფორმის თუნუქის დეტალი. წარმოების შესაძლებლობა, ზომები და ფასი შეათანხმეთ ნახაზის ან ნიმუშის მიხედვით.",
    "Деталь из листового металла нестандартной формы. Возможность изготовления, размеры и цену согласуйте по чертежу или образцу.",
    "A custom sheet metal component. Confirm feasibility, dimensions and price from a drawing or sample."
  ]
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
        description_ka, description_ru, description_en = DESCRIPTIONS[key]
        _, added = CatalogueProduct.objects.get_or_create(
            slug=product_slug,
            defaults={"category": category, "name_ka": ka, "name_ru": ru, "name_en": en,
                      "description_ka": description_ka, "description_ru": description_ru, "description_en": description_en,
                      "published": False, "featured": False, "position": created, **prices},
        )
        if added:
            created += 1
        else:
            skipped += 1
    return created, skipped
