"""Quote requests: separate from payments and confirmed sales."""
import re
import time
from django import forms
from django.conf import settings
from django.db import DatabaseError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_http_methods
from django.views.decorators.cache import never_cache
from .public_seo import page, products, catalogue_path
from store.models import QuoteRequest

COPY = {
  "ka": {
    "request": "ფასის მოთხოვნა",
    "intro": "მოგვაწოდეთ დეტალის პარამეტრები. ზუსტ ფასსა და დამზადების ვადას საწარმოსთან შეათანხმებთ.",
    "name": "სახელი",
    "phone": "ტელეფონი",
    "dimensions": "ზომები",
    "quantity": "რაოდენობა",
    "material": "მასალა",
    "thickness": "სისქე",
    "color": "ფერი",
    "details": "დამატებითი ინფორმაცია",
    "send": "მოთხოვნის გაგზავნა",
    "consent": "ვეთანხმები ჩემი საკონტაქტო მონაცემების გამოყენებას ამ მოთხოვნაზე პასუხის გასაცემად.",
    "success": "მოთხოვნა მიღებულია. დასაზუსტებლად დაგიკავშირდებით.",
    "disabled": "ონლაინ მოთხოვნების მიღება ჯერ არ არის ჩართული. გამოიყენეთ ტელეფონი ან Facebook.",
    "invalid": "შეამოწმეთ შევსებული ველები.",
    "phone_invalid": "მიუთითეთ მოქმედი ტელეფონის ნომერი.",
    "limited": "ახალი მოთხოვნის გაგზავნამდე ცოტა ხნით მოიცადეთ.",
    "required": "სავალდებულო ველი",
    "error": "მოთხოვნა ვერ გაიგზავნა. დაგვიკავშირდით ტელეფონით."
  },
  "ru": {
    "request": "Запрос стоимости",
    "intro": "Укажите параметры детали. Точную стоимость и срок изготовления согласуем с вами.",
    "name": "Имя",
    "phone": "Телефон",
    "dimensions": "Размеры",
    "quantity": "Количество",
    "material": "Материал",
    "thickness": "Толщина",
    "color": "Цвет",
    "details": "Дополнительная информация",
    "send": "Отправить запрос",
    "consent": "Согласен на использование контактных данных для ответа на этот запрос.",
    "success": "Запрос принят. Мы свяжемся с вами для уточнения.",
    "disabled": "Онлайн-запросы пока недоступны. Свяжитесь с нами по телефону или в Facebook.",
    "invalid": "Проверьте заполненные поля.",
    "phone_invalid": "Укажите действительный номер телефона.",
    "limited": "Подождите немного перед отправкой нового запроса.",
    "required": "Обязательное поле",
    "error": "Не удалось отправить запрос. Позвоните нам."
  },
  "en": {
    "request": "Request a quote",
    "intro": "Tell us the component specifications. Confirm the final price and production time with the manufacturer.",
    "name": "Name",
    "phone": "Phone",
    "dimensions": "Dimensions",
    "quantity": "Quantity",
    "material": "Material",
    "thickness": "Thickness",
    "color": "Colour",
    "details": "Additional details",
    "send": "Send request",
    "consent": "I agree to the use of my contact details to respond to this request.",
    "success": "Request received. We will contact you to confirm the details.",
    "disabled": "Online requests are not enabled yet. Contact us by phone or Facebook.",
    "invalid": "Please check the fields.",
    "phone_invalid": "Enter a valid phone number.",
    "limited": "Please wait before sending another request.",
    "required": "Required field",
    "error": "Could not submit the request. Please call us."
  }
}

class QuoteForm(forms.Form):
    customer_name = forms.CharField(max_length=100)
    phone = forms.CharField(max_length=32, widget=forms.TextInput(attrs={"type": "tel", "autocomplete": "tel"}))
    dimensions = forms.CharField(max_length=200, required=False)
    quantity = forms.IntegerField(min_value=1, max_value=100000, initial=1)
    material = forms.CharField(max_length=160, required=False)
    thickness = forms.CharField(max_length=100, required=False)
    color = forms.CharField(max_length=100, required=False)
    details = forms.CharField(max_length=2000, required=False, widget=forms.Textarea(attrs={"rows": 4}))
    consent = forms.BooleanField()
    website = forms.CharField(required=False, max_length=200, widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"}))

    def __init__(self, *args, lang="ka", **kwargs):
        super().__init__(*args, **kwargs)
        self.copy = COPY[lang]
        for field, label in (("customer_name","name"),("phone","phone"),("dimensions","dimensions"),("quantity","quantity"),("material","material"),("thickness","thickness"),("color","color"),("details","details"),("consent","consent")):
            self.fields[field].label = self.copy[label]
            self.fields[field].error_messages["required"] = self.copy["required"]

    def clean_phone(self):
        value = self.cleaned_data["phone"]
        if not re.fullmatch(r"[+0-9 ()-]{7,32}", value) or not 7 <= len(re.sub(r"\D", "", value)) <= 15:
            raise forms.ValidationError(self.copy["phone_invalid"])
        return value


@never_cache
@require_http_methods(["GET", "POST"])
def quote(request, lang="ka", slug=None):
    copy = COPY[lang]
    suffix = "quote/" + (slug + "/" if slug else "")
    enabled = getattr(settings, "QUOTE_REQUESTS_ENABLED", False) and not settings.LIMONA_DEV_MODE
    product = get_object_or_404(products(), slug=slug) if slug else None
    product_name = getattr(product, "name_" + lang) if product else ""
    form = QuoteForm(request.POST if request.method == "POST" else None, lang=lang)
    message = ""
    saved = request.session.pop("quote_success", False) if request.method == "GET" and enabled else False
    if request.method == "POST":
        if not enabled:
            raise Http404
        now = int(time.time())
        if now - request.session.get("last_quote_at", 0) < 30:
            message = copy["limited"]
        elif form.is_valid() and not form.cleaned_data["website"]:
            fields = {key: value for key, value in form.cleaned_data.items() if key not in ("website", "consent")}
            try:
                QuoteRequest.objects.create(product=product, product_name=product_name, locale=lang, **fields)
            except DatabaseError:
                message = copy["error"]
            else:
                request.session["last_quote_at"] = now
                request.session["quote_success"] = True
                return redirect(catalogue_path(lang, suffix))
        else:
            message = copy["invalid"]
    return page(request, lang, "public/quote.html", suffix, title=copy["request"] + " | LIMONA",
                description=copy["intro"], quote=copy, form=form, enabled=enabled, saved=saved,
                message=message, product_name=product_name, indexable=False)
