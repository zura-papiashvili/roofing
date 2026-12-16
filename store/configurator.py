"""Illustrative cross-section profiles; never infer manufacturing tolerances."""
from django.core.exceptions import ValidationError

PROFILES = {
    "flat": ("ბრტყელი", "Плоский", "Flat"),
    "l": ("L ფორმა", "Г-образный", "L profile"),
    "u": ("U ფორმა", "П-образный", "U profile"),
    "z": ("Z ფორმა", "Z-образный", "Z profile"),
    "ridge": ("ქედი", "Конёк", "Ridge"),
}
KEYS = {"flat": ("a","length"), "l": ("a","b","length"), "u": ("a","b","c","length"), "z": ("a","b","c","length"), "ridge": ("a","b","length")}
SHAPES = [("", "კონფიგურატორის გარეშე")] + [(key, labels[0]) for key, labels in PROFILES.items()]

def validate_limits(profile, limits):
    if not isinstance(limits, dict) or any(key not in KEYS.get(profile, ()) for key in limits):
        raise ValidationError("ზომების პარამეტრები არ შეესაბამება ფორმას.")
    for key, pair in limits.items():
        if (not isinstance(pair, list) or len(pair) != 2 or
                any(type(v) is not int for v in pair) or not 1 <= pair[0] <= pair[1] <= 100000):
            raise ValidationError("თითოეული ზომისთვის მიუთითეთ [მინიმუმი, მაქსიმუმი] მთელ მილიმეტრებში.")

def configuration(product, lang):
    profile = product.profile if product else ""
    if profile not in PROFILES:
        return []
    labels = {"ka": "სიგრძე", "ru": "Длина", "en": "Length"}
    limits = product.dimension_limits
    return [{"key": key, "label": labels[lang] if key == "length" else key.upper(),
             "min": limits.get(key, [1,100000])[0], "max": limits.get(key,[1,100000])[1]}
            for key in KEYS[profile]]
