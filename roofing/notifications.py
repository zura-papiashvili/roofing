"""Optional Telegram alerts: link and request ID only, no customer data."""
import json
import re
from urllib.request import Request, urlopen
from django.conf import settings
from django.urls import reverse
from django.utils import timezone

def configured():
    return bool(re.fullmatch(r"\d+:[A-Za-z0-9_-]+", settings.LIMONA_TELEGRAM_TOKEN)
                and re.fullmatch(r"-?\d+", settings.LIMONA_TELEGRAM_CHAT_ID))

def notify_quote(quote):
    if not configured() or settings.LIMONA_DEV_MODE or quote.telegram_sent_at:
        return False
    link = settings.PUBLIC_ORIGIN + reverse("limona_admin:store_quoterequest_change", args=[quote.pk])
    body = json.dumps({"chat_id":settings.LIMONA_TELEGRAM_CHAT_ID,
                       "text":f"LIMONA — ახალი მოთხოვნა #{quote.pk}\n{link}",
                       "link_preview_options":{"is_disabled":True}}).encode("utf-8")
    request = Request("https://api.telegram.org/bot" + settings.LIMONA_TELEGRAM_TOKEN + "/sendMessage",
                      data=body, headers={"Content-Type":"application/json"}, method="POST")
    try:
        with urlopen(request, timeout=3) as response:
            result = json.loads(response.read(65536))
        if result.get("ok") is not True:
            return False
    except (OSError, ValueError, AttributeError):
        return False
    quote.telegram_sent_at = timezone.now()
    quote.save(update_fields=["telegram_sent_at"])
    return True
