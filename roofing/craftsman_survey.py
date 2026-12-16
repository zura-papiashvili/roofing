"""Private, single-submission manufacturer questionnaire."""
from django import forms
from django.conf import settings
from django.db import DatabaseError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from store.models import CraftsmanSurvey

GROUPS = (
    ("სახურავის დეტალები", (
        ("ridge", "სახურავის კეხი"),
        ("ridge_end", "კეხის დამხშობი"),
        ("valley", "შიდა კუთხე (ენდოვა)"),
        ("verge", "გვერდითი კანტი"),
        ("eaves", "კარნიზის კანტი"),
        ("wall", "კედელთან მისაერთებელი კანტი"),
        ("parapet", "პარაპეტის გადახურვა"),
    )),
    ("წყალსაწრეტი სისტემა", (
        ("gutter", "წყლის ღარი"),
        ("pipe", "ჩამოსაშვები მილი"),
        ("elbow", "მილის მუხლი"),
        ("funnel", "წყლის შემკრები ძაბრი"),
        ("gutter_end", "ღარის დამხშობი"),
        ("gutter_bracket", "ღარის სამაგრი"),
        ("gutter_corner", "ღარის კუთხე"),
        ("pipe_bracket", "მილის სამაგრი"),
    )),
    ("სხვა ლითონის ნაწარმი", (
        ("chimney_cap", "საკვამურის ქუდი"),
        ("chimney_flashing", "საკვამურის შემოსაკრავი"),
        ("window_sill", "ფანჯრის გარე რაფა"),
        ("vent_cap", "ვენტილაციის ქუდი"),
        ("custom", "არასტანდარტული დეტალები შეკვეთით"),
    )),
)
ITEMS = dict(item for _, group in GROUPS for item in group)
MATERIALS = ("მოთუთიებული თუნუქი", "ფერადი თუნუქი", "ალუმინი", "უჟანგავი ლითონი", "სპილენძი")
SERVICES = ("მონტაჟი", "ადგილზე მიტანა", "ზომების ადგილზე აღება", "ინდივიდუალური შეკვეთები", "საბითუმო შეკვეთები")
EXTRA = {
    "other_products": "სხვა ნაწარმი და ფასი",
    "other_material": "სხვა მასალა",
    "thickness": "თუნუქის სისქე",
    "colors": "ფერები",
    "lead_time": "რამდენ ხანში ამზადებთ შეკვეთას?",
    "experience": "რამდენი წელია ამ საქმეს აკეთებთ?",
    "address": "სახელოსნოს მისამართი",
    "phone": "ტელეფონის ნომერი",
    "notes": "სხვა ინფორმაცია",
}

class PriceField(forms.DecimalField):
    def to_python(self, value):
        if isinstance(value, str) and "," in value and "." not in value:
            value = value.replace(",", ".")
        return super().to_python(value)

class SurveyForm(forms.Form):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for key, name in ITEMS.items():
            self.fields[key] = forms.BooleanField(required=False, label="ვამზადებ — " + name)
            for unit, label in (("meter", "1 მეტრის ფასი (₾)"), ("piece", "1 ცალის ფასი (₾)")):
                self.fields[key + "_" + unit] = PriceField(
                    required=False, min_value=0, max_digits=10, decimal_places=2, label=label,
                    widget=forms.TextInput(attrs={"inputmode":"decimal","placeholder":"მაგ. 12.50","autocomplete":"off"}),
                    error_messages={"invalid":"ჩაწერეთ ფასი რიცხვით, მაგალითად 12.50.", "min_value":"ფასი არ უნდა იყოს უარყოფითი.", "max_digits":"ფასი ძალიან დიდია.", "max_decimal_places":"ჩაწერეთ მაქსიმუმ ორი ციფრი მძიმის შემდეგ."},
                )
            self.fields[key+"_note"] = forms.CharField(required=False, max_length=250, label="ზომა ან სხვა პირობა", widget=forms.TextInput(attrs={"placeholder":"თუ საჭიროა"}))
        for name, options, label in (("materials", MATERIALS, "რა მასალით მუშაობთ?"), ("services", SERVICES, "რას სთავაზობთ კლიენტს?")):
            self.fields[name] = forms.MultipleChoiceField(required=False, choices=[(x,x) for x in options], widget=forms.CheckboxSelectMultiple, label=label)
        for key, label in EXTRA.items():
            widget = forms.Textarea(attrs={"rows":3}) if key in ("other_products","notes") else forms.TextInput(attrs={"inputmode":"tel"} if key=="phone" else {})
            self.fields[key] = forms.CharField(required=False, max_length=2000 if key in ("other_products","notes") else 250, label=label, widget=widget)

    def clean(self):
        data = super().clean()
        if not any(data.get(k) for k in ITEMS) and not data.get("other_products"):
            raise forms.ValidationError("მონიშნეთ მინიმუმ ერთი ნაწარმი ან ჩაწერეთ სხვა ნაწარმი.")
        return data

    def grouped_rows(self):
        return [(title, [(key, name, self[key], self[key+"_meter"], self[key+"_piece"], self[key+"_note"]) for key,name in group]) for title,group in GROUPS]

    def payload(self):
        d = self.cleaned_data
        products = []
        for key, name in ITEMS.items():
            if d[key]:
                products.append({"key":key,"name":name, **{unit: str(d[key+"_"+unit]) if d[key+"_"+unit] is not None else "" for unit in ("meter","piece")}, "note":d[key+"_note"]})
        return {"products":products, "materials":d["materials"], "services":d["services"], **{key:d[key] for key in EXTRA}}

@never_cache
@require_http_methods(["GET", "POST"])
def survey(request, token):
    if settings.LIMONA_DEV_MODE:
        raise Http404
    invitation = get_object_or_404(CraftsmanSurvey, token=token, active=True)
    form = SurveyForm(request.POST if request.method == "POST" else None)
    message = ""
    if request.method == "POST" and invitation.submitted_at is None and form.is_valid():
        try:
            CraftsmanSurvey.objects.filter(pk=invitation.pk, active=True, submitted_at__isnull=True).update(answers=form.payload(), submitted_at=timezone.now())
        except DatabaseError:
            message = "შენახვა ვერ მოხერხდა. კიდევ ერთხელ დააჭირეთ გაგზავნას."
        else:
            return redirect(reverse("craftsman_survey", kwargs={"token":token}))
    response = render(request, "public/craftsman_survey.html", {"form":form, "groups":form.grouped_rows(), "extra":[form[k] for k in EXTRA], "submitted":invitation.submitted_at is not None, "message":message})
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Language"] = "ka"
    return response
