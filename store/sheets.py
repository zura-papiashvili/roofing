"""Reference sheet prices in tetri per m². Only listed combinations are valid."""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings

from .configurator import KEYS


# Snapshot 2026-12-20. Exclude fixed-size packs sold in different units.
# Each row is (finish, thickness in hundredths of a mm, width in mm, rate, colours).
ROWS = (
    ("gloss", 35, 1250, 960, "3005 6005 8019 9002 9006"),
    ("gloss", 35, 1250, 980, "7024"),
    ("gloss", 40, 1250, 1100, "3005 6005 8004 8019 9006"),
    ("gloss", 40, 1250, 1130, "7024"),
    ("gloss", 45, 1250, 1240, "3005 5002 5005 6005 8004 8019 9006"),
    ("gloss", 45, 1250, 1270, "7016 7024"),
    ("gloss", 50, 1250, 1380, "3005 5005 6005 8004 8019 9006"),
    ("gloss", 50, 1250, 1410, "7016 7024"),
    ("texture", 45, 1250, 1340, "3005 6005 8004 8019 9005"),
    ("texture", 45, 1250, 1370, "7016 7024"),
    ("texture", 50, 1250, 1480, "3005 6005 8004 8019 9005 9006"),
    ("texture", 50, 1250, 1510, "7016 7024"),
    ("zinc", 30, 1250, 920, "-"),
    ("zinc", 30, 1000, 900, "-"),
    ("zinc", 35, 1250, 1010, "-"),
    ("zinc", 35, 1000, 1010, "-"),
    ("zinc", 40, 1250, 1150, "-"),
    ("zinc", 40, 1000, 1150, "-"),
    ("zinc", 45, 1250, 1280, "-"),
    ("zinc", 45, 1000, 1280, "-"),
    ("zinc", 50, 1250, 1410, "-"),
    ("zinc", 60, 1250, 1720, "-"),
    ("zinc", 60, 1000, 1720, "-"),
    ("zinc", 70, 1250, 2010, "-"),
    ("zinc", 70, 1000, 2010, "-"),
    ("zinc", 80, 1250, 2300, "-"),
    ("zinc", 80, 1000, 2300, "-"),
    ("zinc", 100, 1000, 2880, "-"),
    ("zinc", 120, 1000, 3460, "-"),
    ("zinc", 150, 1000, 4340, "-"),
)

# Screen approximations, not colour standards.
SWATCHES = {
    "3005": "#5e202c", "5002": "#20214f", "5005": "#005387", "6005": "#124638",
    "7016": "#383e42", "7024": "#484b52", "8004": "#924e36",
    "8019": "#413a3a", "9002": "#d8d9cd", "9005": "#17191b",
    "9006": "#a5a8a7", "-": "#bac4ca",
}
CATALOGUE = {
    f"{finish}-{gauge}-{width}-{ral}": {
        "finish": finish, "thickness": f"{gauge / 100:.2f}", "width": width,
        "ral": ral, "hex": SWATCHES[ral], "rate": rate, "origin": "cn",
    }
    for finish, gauge, width, rate, codes in ROWS for ral in codes.split()
}
# Premium raw material variants, kept distinct from the existing keys.
for finish, rate in (("gloss", 1990), ("texture", 2100)):
    CATALOGUE[f"{finish}-45-1250-9006-kr"] = {
        "finish": finish, "thickness": "0.45", "width": 1250, "ral": "9006",
        "hex": SWATCHES["9006"], "rate": rate, "origin": "kr",
    }
DEFAULT_SHEET = "texture-50-1250-9005"
# These linear flashings can be estimated from an already measured blank.
BLANK_PRODUCTS = {"pipe", "gutter", "valley", "verge", "eaves", "parapet", "window-sill"}
DEFAULT_LIMITS = {"a": (1, 1250), "b": (1, 1250), "c": (1, 1250), "length": (200, 15000)}


def stock_lengths(slug):
    if slug == "pipe":
        return (4000, 6000, 8000)
    if slug in BLANK_PRODUCTS or slug == "ridge":
        return (3000,)
    return ()


def profiles(product):
    if not product:
        return ("ridge", "l", "u", "z", "flat")
    if product.profile in KEYS:
        return (product.profile,)
    if product.slug == "ridge":
        return ("ridge",)
    if product.slug in BLANK_PRODUCTS:
        return ("flat",)
    # Fittings and unconfigured parts need a manual quote.
    return ()


def limits(product):
    result = dict(DEFAULT_LIMITS)
    if product and product.slug == "ridge":
        result["length"] = (2000, 3000)
    if product:
        for key, (low, high) in product.dimension_limits.items():
            start, end = DEFAULT_LIMITS[key]
            result[key] = (max(start, low), min(end, high))
    lengths = stock_lengths(getattr(product, "slug", None))
    if lengths:
        result["length"] = (min(lengths), max(lengths))
    return result


def fabrication_rate():
    return max(0, settings.SHEET_FABRICATION_TETRI_PER_M)


def read_int(params, key, bounds):
    raw = params.get(key, "")
    if not (isinstance(raw, str) and 1 <= len(raw) <= 6 and raw.isascii() and raw.isdigit()):
        raise ValueError(key)
    value = int(raw)
    if not bounds[0] <= value <= bounds[1]:
        raise ValueError(key)
    return value


@dataclass(frozen=True)
class Selection:
    sheet: dict
    profile: str
    dimensions: dict
    quantity: int

    @property
    def width(self):
        return sum(v for k, v in self.dimensions.items() if k != "length")

    def estimate(self):
        """Allow reuse of offcuts. Show the full-width alternative separately."""
        if not self.profile:
            return None
        stock = self.sheet["width"]
        strips = stock // self.width
        sheets = (self.quantity + strips - 1) // strips
        length = self.dimensions["length"]
        area = self.width * length * self.quantity
        whole_area = stock * length * sheets
        rate = self.sheet["rate"]

        def money(tetri):
            return (Decimal(tetri) / 100).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)

        work = Decimal(length * self.quantity * fabrication_rate()) / 1000
        metal = Decimal(area * rate) / 1_000_000
        whole = Decimal(whole_area * rate) / 1_000_000
        return {
            "material": money(metal), "work": money(work), "total": money(metal) + money(work),
            "unit": money((metal + work) / self.quantity), "whole": money(whole) + money(work),
            "strips": strips, "sheets": sheets, "trim": stock % self.width,
        }


def parse_selection(params, product=None):
    sheet = CATALOGUE.get(params.get("sheet"))
    if not sheet:
        raise ValueError("sheet")
    choices = profiles(product)
    profile = params.get("profile", "")
    if profile not in (choices or ("",)):
        raise ValueError("profile")
    quantity = read_int(params, "quantity", (1, 100000))
    bounds = limits(product)
    dimensions = {k: read_int(params, k, bounds[k]) for k in KEYS.get(profile, ())}
    lengths = stock_lengths(getattr(product, "slug", None))
    if lengths and profile and dimensions.get("length") not in lengths:
        raise ValueError("length")
    selection = Selection(sheet, profile, dimensions, quantity)
    if selection.width > sheet["width"]:
        raise ValueError("width")
    return selection
