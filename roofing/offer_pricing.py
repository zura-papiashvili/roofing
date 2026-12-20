"""Mix calculated flashings with catalogue-priced finished accessories."""
from decimal import Decimal, ROUND_HALF_UP

from store.models import CatalogueProduct
from store.sheets import CATALOGUE


FIELDS = {"name", "section", "product_id", "sheet", "profile", "a", "b", "c",
          "length", "quantity", "coverage_mm", "overlap_mm"}


def offer_line(item, customer_type, calculate):
    if not isinstance(item, dict) or set(item) - FIELDS:
        raise ValueError("Invalid item fields")
    name = item.get("name")
    section = item.get("section", "")
    if not isinstance(name, str) or not name.strip() or len(name) > 160:
        raise ValueError("Invalid item name")
    if not isinstance(section, str) or len(section) > 100:
        raise ValueError("Invalid section")
    # Preserve building groups for clients with the original MCP input schema.
    if not section and " | " in name:
        section, name = name.split(" | ", 1)
    if len(section) > 100 or not name.strip():
        raise ValueError("Invalid section")
    clean = {**item, "name": name.strip(), "section": section.strip()}
    product_id = item.get("product_id")
    sheet = item.get("sheet", "")
    legacy_product = isinstance(sheet, str) and sheet.startswith("product:")
    if legacy_product:
        raw_id = sheet.removeprefix("product:")
        if not raw_id.isascii() or not raw_id.isdigit():
            raise ValueError("Invalid catalogue product")
        parsed_id = int(raw_id)
        if product_id is not None and product_id != parsed_id:
            raise ValueError("Conflicting product IDs")
        product_id = parsed_id
    if product_id is not None:
        if type(product_id) is not int or not 1 <= product_id <= 2147483647:
            raise ValueError("Invalid product ID")
        if not legacy_product and any(key in item for key in ("sheet", "profile", "a", "b", "c", "length", "coverage_mm", "overlap_mm")):
            raise ValueError("Catalogue item cannot specify sheet dimensions")
        quantity = item.get("quantity")
        if type(quantity) is not int or not 1 <= quantity <= 100000:
            raise ValueError("Invalid quantity")
        product = CatalogueProduct.objects.filter(pk=product_id, published=True, category__active=True).first()
        if product is None or product.price_per_piece is None:
            raise ValueError("Confirmed per-piece price required")
        price = product.price_per_piece
        if not price.is_finite() or price < 0:
            raise ValueError("Invalid catalogue price")
        total = (price * quantity).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
        # Legacy clients supply required sheet/profile/dimension placeholders.
        # They have no manufacturing meaning and are never persisted or shown.
        return {
            "input": {"name": clean["name"], "section": clean["section"],
                      "product_id": product.pk, "quantity": quantity},
            "material_spec": {"product_name": product.name_ka, "dimensions": product.dimensions,
                              "material": product.material, "thickness": product.thickness, "colors": product.colors},
            "estimate": {"kind": "catalogue", "quantity": quantity, "unit": price,
                         "material": Decimal("0.00"), "work": Decimal("0.00"), "total": total},
        }
    params = {k: v for k, v in clean.items() if k not in ("name", "section")}
    result = calculate("calculate_price", {**params, "customer_type": customer_type})
    return {
        "input": clean,
        "material_spec": {k: v for k, v in CATALOGUE[clean["sheet"]].items() if k != "hex"},
        "estimate": {k: v for k, v in result.items() if k not in ("material_purchase_estimate", "material_margin_before_other_costs")},
    }
