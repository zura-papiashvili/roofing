"""First-party aggregate event counts: no identifiers, URLs or form values."""
from django.conf import settings
from django.db import DatabaseError, transaction
from django.db.models import F
from django.http import HttpResponse
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.decorators.cache import never_cache
from store.models import DailyPublicEvent, PUBLIC_SOURCES

EVENTS = {"calc_open", "calc_start", "calc_result", "view", "call", "facebook", "catalogue_click", "quote_click", "product_click", "search", "quote_sent", "maps_click"}
PAGES = {"home", "catalogue", "product", "quote"}
LANGUAGES = {"ka", "ru", "en"}

@never_cache
@require_POST
def track(request):
    if not settings.PUBLIC_ANALYTICS_ENABLED or settings.LIMONA_DEV_MODE:
        return HttpResponse(status=204)
    if request.headers.get("DNT") == "1" or request.headers.get("Sec-GPC") == "1":
        return HttpResponse(status=204)
    if request.content_type != "application/x-www-form-urlencoded":
        return HttpResponse(status=400)
    if set(request.POST) not in ({"event", "page", "lang", "csrfmiddlewaretoken"}, {"event", "page", "lang", "source", "csrfmiddlewaretoken"}):
        return HttpResponse(status=400)
    event, page, lang = (request.POST.get(k, "") for k in ("event", "page", "lang"))
    source = request.POST.get("source", "unknown")
    if source not in dict(PUBLIC_SOURCES):
        return HttpResponse(status=400)
    if event not in EVENTS or page not in PAGES or lang not in LANGUAGES:
        return HttpResponse(status=400)
    try:
        with transaction.atomic():
            row, _ = DailyPublicEvent.objects.get_or_create(day=timezone.localdate(), event=event, page=page, language=lang, source=source)
            DailyPublicEvent.objects.filter(pk=row.pk).update(count=F("count") + 1)
    except DatabaseError:
        return HttpResponse(status=503)
    return HttpResponse(status=204)
