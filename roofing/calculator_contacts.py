"""Calculator enquiries and staff-only reporting."""
import re
from datetime import timedelta

from django import forms
from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import DatabaseError, transaction
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from store.models import CatalogueProduct, DailyPublicEvent, PUBLIC_SOURCES, QuoteRequest

KINDS = {"roof": "3D სახურავი", "sheet": "ფურცლის ხარჯი", "unit": "პროდუქტის ფასი"}
SOURCES = dict(PUBLIC_SOURCES)


class Contact(forms.Form):
    first = forms.CharField(max_length=49)
    last = forms.CharField(max_length=49)
    phone = forms.CharField(max_length=32)
    kind = forms.ChoiceField(choices=list(KINDS.items()))
    lang = forms.ChoiceField(choices=[(k, k) for k in ("ka", "ru", "en")])
    slug = forms.SlugField(required=False, max_length=100)
    source = forms.ChoiceField(choices=PUBLIC_SOURCES)
    key = forms.UUIDField()
    summary = forms.CharField(max_length=1800)

    def clean_phone(self):
        value = re.sub(r"[ ()-]", "", self.cleaned_data["phone"])
        if not re.fullmatch(r"\+?[0-9]{8,15}", value) or len(set(value.lstrip("+"))) < 2:
            raise forms.ValidationError("phone")
        if re.fullmatch(r"5[0-9]{8}", value):
            return "+995" + value
        if re.fullmatch(r"9955[0-9]{8}", value):
            return "+" + value
        return value

    def clean(self):
        data = super().clean()
        for field in ("first", "last"):
            name = data.get(field, "")
            if not any(c.isalpha() for c in name) or not all(c.isalpha() or c in " -'’." for c in name):
                self.add_error(field, "name")
        return data


@never_cache
@require_POST
def capture(request):
    if settings.LIMONA_DEV_MODE or len(request.body) > 32000:
        return JsonResponse({"ok": False}, status=400)
    form = Contact(request.POST)
    if not form.is_valid():
        return JsonResponse({"fields": list(form.errors)}, status=400)
    d = form.cleaned_data
    kind = d["kind"]
    product = None
    if d["slug"]:
        product = CatalogueProduct.objects.filter(slug=d["slug"], published=True, category__active=True).first()
    if (d["slug"] and not product) or (kind == "unit" and not product):
        return JsonResponse({"ok": False}, status=400)
    token = salted_hmac("calculator", str(d["key"]) + "|" + d["phone"]).hexdigest()
    lock = "calc:" + token
    if not cache.add(lock, "busy", 60):
        if cache.get(lock) == "done":
            return JsonResponse({"ok": True})
        return JsonResponse({"ok": False}, status=409)
    try:
        with transaction.atomic():
            recent = QuoteRequest.objects.filter(phone=d["phone"], created_at__gte=timezone.now()-timedelta(minutes=10))
            if not recent.filter(configuration__submission=token).exists():
                if recent.filter(configuration__kind="calculator").count() >= 12:
                    cache.delete(lock)
                    return JsonResponse({"ok": False}, status=429)
                QuoteRequest.objects.create(
                    customer_name=d["first"] + " " + d["last"], phone=d["phone"],
                    product=product, product_name=product.name_ka if product else KINDS[kind],
                    locale=d["lang"], details="კალკულატორი · " + KINDS[kind] + "\n" + d["summary"],
                    configuration={"kind": "calculator", "calculator": kind, "source": d["source"],
                                   "submission": token, "first_name": d["first"], "last_name": d["last"]})
    except DatabaseError:
        cache.delete(lock)
        return JsonResponse({"ok": False}, status=503)
    cache.set(lock, "done", 600)
    return JsonResponse({"ok": True})


@require_GET
def panel(request):
    if not request.user.has_perm("store.view_quoterequest"):
        raise PermissionDenied
    days = int(request.GET["days"]) if request.GET.get("days") in {"7","14","30","90"} else 30
    today = timezone.localdate()
    start = today - timedelta(days=days-1)
    all_leads = QuoteRequest.objects.filter(configuration__kind="calculator")
    leads = all_leads.filter(created_at__date__range=(start,today))
    events = DailyPublicEvent.objects.filter(day__range=(start,today))
    totals = dict(events.values_list("event").annotate(n=Sum("count")).order_by())
    daily = dict(leads.annotate(day=TruncDate("created_at")).values_list("day").annotate(n=Count("pk")).order_by())
    views = dict(events.filter(event="view").values_list("day").annotate(n=Sum("count")).order_by())
    dates = [start+timedelta(days=i) for i in range(days)]
    trend = [(day, views.get(day,0), daily.get(day,0)) for day in dates]
    stats = leads.aggregate(total=Count("id"), contacts=Count("phone",distinct=True),
        fresh=Count("pk",filter=Q(status="new")), accepted=Count("pk",filter=Q(status="accepted")))
    metrics = [("განაცხადი",stats["total"]),("უნიკალური ნომერი",stats["contacts"]),
        ("ახალი",stats["fresh"]),("მიღებული",stats["accepted"]),("გვერდის ნახვა",totals.get("view",0)),
        ("დარეკვის კლიკი",totals.get("call",0)),("რუკის კლიკი",totals.get("maps_click",0)),
        ("Facebook კლიკი",totals.get("facebook",0))]
    def grouped(field, labels):
        return [(labels.get(key,key),n) for key,n in leads.values_list(field).annotate(n=Count("pk")).order_by("-n")[:10]]
    metrics.extend([("ფორმის ჩვენება",totals.get("calc_open",0)),
                    ("შევსების დაწყება",totals.get("calc_start",0)),
                    ("შედეგის გახსნა",totals.get("calc_result",0)),
                    ("ფასის მოთხოვნის კლიკი",totals.get("quote_click",0))])
    groups = [("კალკულატორები",grouped("configuration__calculator",KINDS)),
              ("განაცხადების წყარო",grouped("configuration__source",SOURCES)),
              ("პროდუქტები",grouped("product_name",{})),
              ("სტატუსები",grouped("status",dict(QuoteRequest.Status.choices)))]
    statuses = dict(QuoteRequest.Status.choices)
    status = request.GET.get("status","")
    kind = request.GET.get("kind","")
    if status in statuses:
        leads = leads.filter(status=status)
    if kind in KINDS:
        leads = leads.filter(configuration__calculator=kind)
    page = Paginator(leads.order_by("-created_at","-id"),25).get_page(request.GET.get("p"))
    for item in page:
        item.origin = SOURCES.get(item.configuration.get("source"),"—")
        item.tool = KINDS.get(item.configuration.get("calculator"),"—")
    return render(request,"admin/calculator_panel.html",dict(
        days=days, periods=[7,14,30,90], start=start, today=today, metrics=metrics,
        groups=groups, trend=trend, peak=max(daily.values(), default=0), page=page,
        status=status, statuses=statuses.items(), kind=kind, kinds=KINDS.items()))
