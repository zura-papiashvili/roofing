"""Customer-facing offer views. Public output is an explicit allowlist."""
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from django.conf import settings
from django.core import signing
from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from store.models import QuoteRequest


def offer_links(obj):
    token = signing.Signer(salt="limona-offer-link-v1").sign(str(obj.pk))
    base = settings.PUBLIC_ORIGIN.rstrip("/")
    return {
        "share_url": base + reverse("offer_view", kwargs={"token": token}),
        "pdf_url": base + reverse("offer_pdf", kwargs={"token": token}),
    }


def resolve_offer(token):
    try:
        value = signing.Signer(salt="limona-offer-link-v1").unsign(token)
        if not value.isascii() or not value.isdigit() or not 1 <= int(value) <= 2147483647:
            raise ValueError
        return QuoteRequest.objects.get(
            pk=int(value), configuration__kind="mcp_offer",
        )
    except (signing.BadSignature, ValueError, QuoteRequest.DoesNotExist):
        raise Http404("Offer not found")


def customer_offer(obj):
    """Never pass configuration, purchase prices or internal notes to renderers."""
    groups = {}
    material_total = Decimal("0")
    work_total = Decimal("0")
    catalogue_total = Decimal("0")
    for line in obj.configuration.get("items", []):
        spec = line.get("input", {})
        estimate = line.get("estimate", {})
        material = line.get("material_spec", {})
        finish = {"zinc": "მოთუთიებული", "gloss": "პრიალა", "texture": "ტექსტურირებული"}.get(material.get("finish"), "")
        section = spec.get("section", "") or "დეტალები"
        dimensions = " / ".join(
            f"{'სიგრძე' if key == 'length' else key.upper()}: {spec[key]}" for key in ("a", "b", "c", "length") if key in spec
        )
        item = {
            "name": spec.get("name", ""),
            "dimensions": dimensions + " მმ",
            "material": f'{material.get("thickness", "")} მმ / {finish} / RAL {material.get("ral", "-")}',
            "quantity": estimate.get("quantity", spec.get("quantity", 0)),
            "overlap_mm": estimate.get("overlap_mm", spec.get("overlap_mm", 0)),
            "unit": estimate.get("unit", ""),
            "material_price": estimate.get("material", "0.00"),
            "work": estimate.get("work", "0.00"),
            "total": estimate.get("total", "0.00"),
        }
        item["is_catalogue"] = estimate.get("kind") == "catalogue"
        if item["is_catalogue"]:
            item["dimensions"] = material.get("dimensions", "")
            item["material"] = " / ".join(str(material.get(key, "")) for key in ("material", "thickness", "colors") if material.get(key)) or "მზა აქსესუარი, კატალოგის ფასი"
            item["overlap_mm"] = None
            catalogue_total += Decimal(str(item["total"]))
        group = groups.setdefault(section, {"name": section, "items": [], "total": Decimal("0")})
        group["items"].append(item)
        group["total"] += Decimal(str(item["total"]))
        material_total += Decimal(str(item["material_price"]))
        work_total += Decimal(str(item["work"]))
    return {
        "number": f"LIM-{obj.pk:06d}", "customer_name": obj.customer_name,
        "created_at": obj.created_at, "updated_at": obj.updated_at,
        "draft": obj.status == "new",
        "groups": list(groups.values()), "total": obj.quoted_price,
        "material_total": material_total, "work_total": work_total, "catalogue_total": catalogue_total,
        "company_discount": obj.configuration.get("customer_type") == "company",
        **offer_links(obj),
    }


def protect_response(response):
    response["X-Robots-Tag"] = "noindex, nofollow, noarchive"
    response["Referrer-Policy"] = "no-referrer"
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@require_safe
@never_cache
def offer_view(request, token):
    return protect_response(render(request, "public/offer.html", {
        "offer": customer_offer(resolve_offer(token)),
    }))


def make_pdf(data):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    font_name = "LimonaOffer"
    if font_name not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(font_name, str(Path(__file__).parent / "fonts" / "DejaVuSans.ttf")))
    style = ParagraphStyle("offer", fontName=font_name, fontSize=9, leading=14)
    title = ParagraphStyle("title", parent=style, fontSize=20, leading=27, spaceAfter=12)
    def p(text):
        return Paragraph(escape(str(text)), style)
    out = BytesIO()
    doc = SimpleDocTemplate(out, pagesize=A4, rightMargin=36, leftMargin=36,
                            topMargin=36, bottomMargin=42, title=data["number"], author="LIMONA")
    from django.utils import timezone
    story = [Paragraph("LIMONA", title), p("სახურავის აქსესუარები / limona.ge"),
             Spacer(1, 14), p("კომერციული შეთავაზება " + data["number"]),
             p(data["customer_name"]), p(timezone.localtime(data["created_at"]).strftime("%d.%m.%Y"))]
    if data["draft"]:
        story.append(p("საორიენტაციო მონახაზი"))
    for group in data["groups"]:
        story += [Spacer(1, 16), p(group["name"]), Spacer(1, 8)]
        rows = [[p(x) for x in ("დეტალი / ზომები", "ცალი", "ერთ. GEL", "ჯამი GEL")]]
        for item in group["items"]:
            detail = item["name"] + "\n" + item["dimensions"] + "\n" + item["material"]
            if not item["is_catalogue"]:
                detail += f'\nგადადება: {item["overlap_mm"]} მმ'
            rows.append([Paragraph(escape(detail).replace("\n", "<br/>"), style),
                         p(item["quantity"]), p(item["unit"]), p(item["total"])])
        rows.append([p("შუალედური ჯამი"), "", "", p(f'{group["total"]:.2f}')])
        table = Table(rows, colWidths=[295, 45, 83, 100], repeatRows=1, hAlign="LEFT")
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e4eaf0")),
            ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#f0f4f7")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("LINEBELOW", (0, 0), (-1, -1), .3, colors.HexColor("#cbd5e1")),
        ]))
        story.append(table)
    story += [Spacer(1, 16), p(f'მზა აქსესუარები: {data["catalogue_total"]:.2f} GEL'), p(f'თუნუქის მასალა: {data["material_total"]:.2f} GEL'),
              p(f'დამზადება: {data["work_total"]:.2f} GEL'),
              p(f'სულ: {data["total"]} GEL')]
    if data["company_discount"]:
        story.append(p("თუნუქის მასალაზე 10% ფასდაკლება გათვალისწინებულია. მზა აქსესუარები დათვლილია კატალოგის ფასებით."))
    story += [Spacer(1, 12), p("ფასი მოიცავს მხოლოდ ჩამოთვლილ დეტალებსა და დამზადებას."),
              p("ზომები და მონაკვეთების სიგრძეები პირობითია და საბოლოოდ დასაზუსტებელია. მონტაჟი, ტრანსპორტი და გადასახადების პირობები ცალკე დასაზუსტებელია.")]
    def footer(canvas, document):
        canvas.setFont(font_name, 8)
        canvas.drawString(36, 23, data["number"])
        canvas.drawRightString(A4[0] - 36, 23, str(document.page))
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return out.getvalue()


@require_safe
@never_cache
def offer_pdf(request, token):
    data = customer_offer(resolve_offer(token))
    response = HttpResponse(make_pdf(data), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{data["number"]}.pdf"'
    return protect_response(response)

