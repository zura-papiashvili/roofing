import io
from decimal import Decimal
from PIL import Image, ImageOps
from django.core import signing
from django.db import transaction
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from store.models import CatalogueProduct, TechnicalCard
from store.sheets import CATALOGUE, stock_lengths

signer = signing.TimestampSigner(salt="limona-technical-v1")
TEXT = {"title", "material", "shape", "note", "fixing", "colour"}
NUM = set("ABCD") | set("angle length low high width seam lap thickness stock stockL yieldCount spacing price minW maxW".split())
CHOICES = {"direction": ("long", "cross"), "unit": ("m", "pc"), "mode": ("sheet", "ready")}


def valid(rows, final=False):
    if not isinstance(rows, list) or not 1 <= len(rows) <= 25:
        return False
    for row in rows:
        if not isinstance(row, dict) or row.keys() - TEXT - NUM - CHOICES.keys():
            return False
        for k, v in row.items():
            if not isinstance(v, str) or len(v) > (1200 if k == "note" else 120) or "\x00" in v:
                return False
            if not v:
                continue
            if k in CHOICES and v not in CHOICES[k]:
                return False
            if k in NUM:
                import re
                if not re.fullmatch(r"[0-9]{1,7}(?:[.][0-9]{1,4})?", v):
                    return False
                if k == "yieldCount" and "." in v:
                    return False
        if final:
            n = lambda k: Decimal(row.get(k) or 0)
            if not row.get("material", "").strip() or not row.get("mode") or not n("price") or not row.get("unit"):
                return False
            if not (n("A") or row.get("shape", "").strip()):
                return False
            if row["unit"] == "m" and not n("length"):
                return False
            if row["mode"] == "sheet":
                if not all(n(k) for k in ("width","length","stock","stockL","thickness","yieldCount")) or not row.get("direction") or not row.get("lap"):
                    return False
                w, l = n("stock"), n("stockL")
                if row["direction"] == "cross":
                    w, l = l, w
                if n("lap") >= n("length") or n("yieldCount") > (w // n("width")) * (l // n("length")):
                    return False
                for lo, key, hi in (("low","length","high"),("minW","width","maxW")):
                    if n(lo) > n(key) or (n(hi) and n(hi) < n(key)):
                        return False
    return True


def jpeg(upload):
    if upload.size > 5_000_000:
        raise ValueError
    with Image.open(upload, formats=["JPEG","PNG","WEBP"]) as im:
        if im.width * im.height > 20000000:
            raise ValueError
        im.thumbnail((1280,1280))
        buf = io.BytesIO()
        ImageOps.exif_transpose(im).convert("RGB").save(buf, "JPEG", quality=80)
        return buf.getvalue()


@never_cache
@require_http_methods(["GET","POST"])
def cards(request, key=None):
    response = handle(request, key)
    response["Referrer-Policy"] = "no-referrer"
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


def handle(request, key):
    import json
    admin = key is None and request.user.is_superuser
    if not admin:
        try:
            if not key or signer.unsign(key, max_age=30*86400) != "workshop":
                raise Http404
        except signing.BadSignature:
            raise Http404
    products = CatalogueProduct.objects.filter(published=True).only("id","name_ka","slug").order_by("id")
    if "photo" in request.GET:
        p = get_object_or_404(products, slug=request.GET["photo"])
        card = get_object_or_404(TechnicalCard, product=p)
        if not card.photo:
            raise Http404
        response = HttpResponse(bytes(card.photo), content_type="image/jpeg")
        response["X-Content-Type-Options"] = "nosniff"
        return response
    if request.method == "POST":
        p = get_object_or_404(products, slug=request.POST.get("slug"))
        action = request.POST.get("action")
        if action not in ("save","photo","remove") and not (admin and action == "approve"):
            return HttpResponse(status=403)
        try:
            data = jpeg(request.FILES["photo"]) if action == "photo" else b""
            rows = json.loads(request.POST.get("rows","[]"))
            if action == "save" and not valid(rows):
                raise ValueError
        except (KeyError, ValueError, OSError, Image.DecompressionBombError, SyntaxError, RecursionError):
            return HttpResponse(status=400)
        with transaction.atomic():
            CatalogueProduct.objects.select_for_update().get(pk=p.pk)
            c, _ = TechnicalCard.objects.get_or_create(product=p)
            if str(c.revision) != request.POST.get("rev"):
                return HttpResponse(status=409)
            if action == "approve":
                if not valid(c.draft, True) or (stock_lengths(p.slug) and any(Decimal(r.get("length") or 0) not in stock_lengths(p.slug) for r in c.draft)):
                    return HttpResponse(status=422)
                c.approved, c.approved_revision = c.draft, c.revision
            else:
                if action == "save":
                    c.draft = rows
                else:
                    c.photo = data
                c.revision += 1
            c.save()
            return JsonResponse({"rev": c.revision, "ok": c.approved_revision == c.revision})
    existing = {c.pk:c for c in TechnicalCard.objects.defer("photo").all()}
    from django.db.models.functions import Length
    photos = set(TechnicalCard.objects.annotate(size=Length("photo")).filter(size__gt=0).values_list("pk",flat=True))
    items = []
    for p in products:
        c = existing.get(p.pk) or TechnicalCard()
        items.append(dict(name=p.name_ka, slug=p.slug, lengths=stock_lengths(p.slug), rows=c.draft, rev=c.revision,
                          ok=bool(c.revision and c.revision == c.approved_revision),
                          photo=p.pk in photos, approved=c.approved if admin else []))
    return render(request, "public/technical.html", dict(items=items, admin=admin,
        sheets=CATALOGUE if admin else {},
        share=request.build_absolute_uri(reverse("technical_cards",args=[signer.sign("workshop")])) if admin else ""))
