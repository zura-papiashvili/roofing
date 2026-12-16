"""Short-lived, single-use administrator enrollment, disabled by default."""
import hashlib
import hmac
import os
import re
import time
from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from store.models import AdminSetupUse

def configuration():
    if settings.LIMONA_DEV_MODE:
        return None
    raw = os.environ.get("LIMONA_ADMIN_SETUP", "")
    digest, _, expires = raw.partition(":")
    if not re.fullmatch("[a-f0-9]{64}", digest) or not expires.isdigit() or int(expires) <= time.time():
        return None
    return digest

class SetupForm(forms.Form):
    token = forms.CharField(label="ერთჯერადი უსაფრთხოების კოდი", max_length=128, widget=forms.PasswordInput(attrs={"autocomplete":"off","spellcheck":"false","autocapitalize":"none"}), error_messages={"required":"ჩასვით ერთჯერადი უსაფრთხოების კოდი."})
    password = forms.CharField(label="ახალი პაროლი", min_length=8, max_length=128, strip=False, widget=forms.PasswordInput(attrs={"autocomplete":"new-password"}))
    confirm = forms.CharField(label="გაიმეორეთ პაროლი", max_length=128, strip=False, widget=forms.PasswordInput(attrs={"autocomplete":"new-password"}))

    def clean(self):
        data = super().clean()
        password = data.get("password")
        if password:
            if password != data.get("confirm"):
                self.add_error("confirm", "პაროლები არ ემთხვევა.")
            try:
                password_validation.validate_password(password, get_user_model()(username="admin"))
            except ValidationError as exc:
                self.add_error("password", exc)
        return data

@never_cache
@require_http_methods(["GET","POST"])
def setup(request):
    digest = configuration()
    if not digest or AdminSetupUse.objects.filter(digest=digest).exists():
        raise Http404
    form = SetupForm(request.POST if request.method == "POST" else None)
    error, success = "", False
    if request.method == "POST":
        # Authenticate the enrollment capability before checking password fields.
        token = request.POST.get("token", "").strip()
        if len(token) > 128 or not hmac.compare_digest(hashlib.sha256(token.encode()).hexdigest(), digest):
            error = "უსაფრთხოების კოდი არასწორია. დააკოპირეთ სრული კოდი და სცადეთ თავიდან."
        elif form.is_valid():
            try:
                with transaction.atomic():
                    AdminSetupUse.objects.create(digest=digest)
                    User = get_user_model()
                    account = User.objects.select_for_update().filter(username="admin").first()
                    if account is None:
                        User.objects.create_superuser(username="admin", password=form.cleaned_data["password"])
                    elif account.is_superuser and account.is_staff and account.is_active:
                        account.set_password(form.cleaned_data["password"])
                        account.save(update_fields=["password"])
                    else:
                        raise ValidationError("არსებული admin ანგარიში არ არის აქტიური ადმინისტრატორი.")
            except IntegrityError:
                raise Http404
            except ValidationError:
                error = "არსებული admin ანგარიშის უფლებები არ შეიცვალა. მიმართეთ სისტემის მფლობელს."
            else:
                success = True
    response = render(request, "public/admin_setup.html", {"form":form,"error":error,"success":success})
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    response.headers["Referrer-Policy"] = "same-origin"
    return response
