from django.contrib import admin
from django import forms
from django.contrib.auth.admin import UserAdmin, GroupAdmin
from django.contrib.auth.models import User, Group
from .models import CatalogueCategory, CatalogueProduct, QuoteRequest, Customer, WorkshopVisit, WorkshopOrder, CataloguePhoto, PUBLIC_SOURCES


class LimonaAdmin(admin.AdminSite):
    site_header = "LIMONA — მართვის პანელი"
    site_title = "LIMONA Admin"
    index_title = "პროდუქციის მართვა"
    site_url = "/"
    index_template = "admin/limona_index.html"

    def get_urls(self):
        from django.urls import path
        return [path("cost-calculator/", self.admin_view(self.cost_calculator), name="cost_calculator")] + super().get_urls()

    def cost_calculator(self, request):
        from django.core.exceptions import PermissionDenied
        from django.template.response import TemplateResponse
        from .costing import CostForm, calculate_cost
        if not request.user.has_perm("store.change_workshoporder"):
            raise PermissionDenied
        form = CostForm(request.POST if request.method == "POST" else None)
        result = calculate_cost(form.cleaned_data) if request.method == "POST" and form.is_valid() else None
        return TemplateResponse(request, "admin/cost_calculator.html", {
            **self.each_context(request), "title": "თვითღირებულების კალკულატორი",
            "form": form, "result": result,
        })

    def index(self, request, extra_context=None):
        from datetime import timedelta
        from django.db.models import Count, Sum, Q
        from django.utils import timezone
        from .models import DailyPublicEvent
        context = dict(extra_context or {})
        today = timezone.localdate()
        if request.user.has_perm("store.view_quoterequest") or request.user.has_perm("store.change_quoterequest"):
            qs = QuoteRequest.objects.all()
            counts = dict(qs.order_by().values_list("status").annotate(n=Count("id")))
            total = sum(counts.values())
            context["crm"] = {
                "kpis": [
                    {"label":"სულ მოთხოვნები","value":total},
                    {"label":"ახალი","value":counts.get("new",0)},
                    {"label":"დასაკავშირებელი (დღეს და ვადაგადაცილებული)","value":qs.filter(follow_up__lte=today).exclude(status__in=["accepted","closed"]).count()},
                    {"label":"მიღებული","value":counts.get("accepted",0)},
                ],
                "statuses":[{"label":label,"count":counts.get(key,0),"percent":round(100*counts.get(key,0)/total) if total else 0} for key,label in QuoteRequest.Status.choices],
            }
        if request.user.has_perm("store.view_workshoporder") or request.user.has_perm("store.change_workshoporder"):
            orders = WorkshopOrder.objects.exclude(status=WorkshopOrder.Status.CANCELLED)
            context["orders"] = orders.aggregate(
                open=Count("id", filter=~Q(status=WorkshopOrder.Status.DELIVERED)),
                ready=Count("id", filter=Q(status=WorkshopOrder.Status.READY)),
                overdue=Count("id", filter=Q(due_date__lt=today) & ~Q(status=WorkshopOrder.Status.DELIVERED)),
            )
        if request.user.has_perm("store.view_workshopvisit") or request.user.has_perm("store.change_workshopvisit"):
            visits = WorkshopVisit.objects.filter(created_at__date__gte=today-timedelta(days=29),created_at__date__lte=today)
            context["visits"] = visits.aggregate(
                total=Count("id"),
                ordered=Count("id", filter=Q(ordered=True)),
            )
            labels = dict(WorkshopVisit._meta.get_field("source").choices)
            context["visit_sources"] = [
                {"label": labels.get(row["source"], "უცნობი"), "visits": row["visits"], "orders": row["orders"],
                 "rate": round(100 * row["orders"] / row["visits"], 1) if row["visits"] else 0}
                for row in visits.order_by().values("source").annotate(visits=Count("id"), orders=Count("id", filter=Q(ordered=True))).order_by("-visits", "source")
            ]
        if request.user.has_perm("store.view_dailypublicevent"):
            events = DailyPublicEvent.objects.filter(day__gte=today-timedelta(days=29),day__lte=today)
            counts = dict(events.order_by().values_list("event").annotate(n=Sum("count")))
            labels = dict(PUBLIC_SOURCES)
            context["web_sources"] = [
                {"label": labels.get(row["source"], "უცნობი"), "views": row["views"] or 0,
                 "calls": row["calls"] or 0, "maps": row["maps"] or 0, "facebook": row["facebook"] or 0}
                for row in events.order_by().values("source").annotate(
                    views=Sum("count", filter=Q(event="view")), calls=Sum("count", filter=Q(event="call")),
                    maps=Sum("count", filter=Q(event="maps_click")), facebook=Sum("count", filter=Q(event="facebook"))
                ).order_by("-views", "source")
            ]
            context["analytics"] = [{"label":label,"value":counts.get(key,0)} for key,label in (("view","გვერდის ნახვები"),("call","დარეკვის ღილაკი"),("facebook","Facebook"),("maps_click","რუკაზე გადასვლა"),("quote_click","ფასის მოთხოვნის ღილაკი"),("product_click","პროდუქტზე გადასვლა"),("quote_sent","გაგზავნილი მოთხოვნები"))]
        return super().index(request, extra_context=context)



catalogue_admin = LimonaAdmin(name="limona_admin")
catalogue_admin.register(User, UserAdmin)
catalogue_admin.register(Group, GroupAdmin)


@admin.register(CatalogueCategory, site=catalogue_admin)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name_ka", "name_ru", "name_en", "active", "position")
    list_editable = ("active", "position")
    search_fields = ("name_ka", "name_ru", "name_en", "slug")


class CataloguePhotoForm(forms.ModelForm):
    upload = forms.FileField(label="ფოტოს ატვირთვა", required=False, widget=forms.ClearableFileInput(attrs={"accept":"image/jpeg,image/png,image/webp"}), help_text="JPG, PNG, WebP; მაქსიმუმ 4 MB. ავტომატურად შემცირდება.")

    class Meta:
        model = CataloguePhoto
        fields = ("position", "alt_ka", "alt_ru", "alt_en")

    def clean_upload(self):
        upload = self.cleaned_data.get("upload")
        if upload:
            from .photo_upload import prepare_photo
            return prepare_photo(upload)
        if not self.instance.pk:
            raise forms.ValidationError("ატვირთეთ ფოტო.")
        return None

    def save(self, commit=True):
        obj = super().save(commit=False)
        if self.cleaned_data.get("upload"):
            obj.photo_data = self.cleaned_data["upload"]
        if commit:
            obj.save()
            self.save_m2m()
        return obj


class CataloguePhotoInline(admin.StackedInline):
    model = CataloguePhoto
    form = CataloguePhotoForm
    fields = ("upload", "position", "alt_ka", "alt_ru", "alt_en")
    extra = 0
    max_num = 12


class DimensionLimitsWidget(forms.MultiWidget):
    keys = ("a", "b", "c", "length")

    def __init__(self, attrs=None):
        widgets = []
        for key in self.keys:
            label = "სიგრძე" if key == "length" else key.upper()
            for bound in ("მინ.", "მაქს."):
                widgets.append(forms.NumberInput(attrs={
                    "min": 1, "max": 100000, "step": 1,
                    "placeholder": label + " " + bound,
                    "aria-label": label + " " + bound,
                    "style": "width:100px;margin:4px",
                }))
        super().__init__(widgets, attrs)

    def decompress(self, value):
        value = value if isinstance(value, dict) else {}
        return [part for key in self.keys for part in value.get(key, [None, None])]


class DimensionLimitsField(forms.MultiValueField):
    def __init__(self, **kwargs):
        super().__init__(
            fields=[forms.IntegerField(required=False, min_value=1, max_value=100000) for _ in range(8)],
            require_all_fields=False, required=False, widget=DimensionLimitsWidget(),
            **kwargs,
        )

    def compress(self, values):
        if not values:
            return {}
        result = {}
        for index, key in enumerate(DimensionLimitsWidget.keys):
            low, high = values[index * 2:index * 2 + 2]
            if low is None and high is None:
                continue
            if low is None or high is None or low > high:
                raise forms.ValidationError("თითოეული დიაპაზონის ორივე ზღვარი სწორად მიუთითეთ.")
            result[key] = [low, high]
        return result


class ProductAdminForm(forms.ModelForm):
    upload_photo = forms.FileField(label="ფოტოს ატვირთვა", required=False, widget=forms.ClearableFileInput(attrs={"accept":"image/jpeg,image/png,image/webp"}), help_text="JPG, PNG, WebP; მაქსიმუმ 4 MB. ფოტო ავტომატურად შემცირდება.")
    remove_photo = forms.BooleanField(label="ატვირთული ფოტოს წაშლა", required=False)

    def clean_upload_photo(self):
        upload = self.cleaned_data.get("upload_photo")
        if upload:
            from .photo_upload import prepare_photo
            return prepare_photo(upload)
        return None

    def save(self, commit=True):
        obj = super().save(commit=False)
        if self.cleaned_data.get("upload_photo"):
            obj.photo_data = self.cleaned_data["upload_photo"]
        elif self.cleaned_data.get("remove_photo"):
            obj.photo_data = b""
        if commit:
            obj.save()
            self.save_m2m()
        return obj

    dimension_limits = DimensionLimitsField(label="ზომების დიაპაზონი (მმ)")
    class Meta:
        model = CatalogueProduct
        fields = "__all__"


@admin.register(CatalogueProduct, site=catalogue_admin)
class ProductAdmin(admin.ModelAdmin):
    inlines = (CataloguePhotoInline,)
    form = ProductAdminForm
    list_display = ("name_ka", "category", "price", "published", "featured", "position")
    list_editable = ("featured", "position")
    search_fields = ("name_ka", "name_ru", "name_en", "slug")
    list_filter = ("published", "featured", "category")
    readonly_fields = ("updated_at",)
    fieldsets = (
        ("ძირითადი ინფორმაცია", {"fields": ("category", "slug", "price_per_meter", "price_per_piece", "price", "position", "featured", "published")}),
        ("ქართული", {"fields": ("name_ka", "description_ka")}),
        ("Русский", {"fields": ("name_ru", "description_ru")}),
        ("English", {"fields": ("name_en", "description_en")}),
        ("ზომების კონფიგურატორი", {"fields": ("profile", "dimension_limits"), "description": 'აირჩიეთ ფორმა. შესაბამისი ზომების მინიმუმი და მაქსიმუმი მიუთითეთ მილიმეტრებში. ორივე ველი შეიძლება ცარიელი დატოვოთ. ცარიელი დიაპაზონი არ ნიშნავს წარმოების გარანტიას.'}),
        ("ტექნიკური მონაცემები", {"fields": ("material", "dimensions", "thickness", "colors", "image_url", "upload_photo", "remove_photo", "updated_at")}),
    )


@admin.register(QuoteRequest, site=catalogue_admin)
class QuoteAdmin(admin.ModelAdmin):
    actions = ("retry_telegram", "create_workshop_orders")

    def has_order_permission(self, request):
        return self.has_change_permission(request) and request.user.has_perm("store.add_workshoporder")

    @admin.action(description="მიღებული მოთხოვნებიდან შეკვეთების შექმნა", permissions=["order"])
    def create_workshop_orders(self, request, queryset):
        from django.db import transaction
        created = 0
        with transaction.atomic():
            for quote in queryset.filter(status=QuoteRequest.Status.ACCEPTED).select_related(None).select_for_update():
                specification = "\n".join(filter(None, [quote.product_name, quote.dimensions, f"რაოდენობა: {quote.quantity}", quote.material, quote.thickness, quote.color, quote.details]))
                _, added = WorkshopOrder.objects.get_or_create(quote=quote, defaults={"customer_name": quote.customer_name, "phone": quote.phone, "specification": specification, "total": quote.quoted_price})
                created += int(added)
        self.message_user(request, f"შეიქმნა {created} შეკვეთა. უკვე არსებული და მიუღებელი მოთხოვნები გამოტოვებულია.")

    @admin.action(description="Telegram შეტყობინების ხელახლა გაგზავნა", permissions=["change"])
    def retry_telegram(self, request, queryset):
        from roofing.notifications import notify_quote, configured
        if not configured():
            self.message_user(request, "Telegram ჯერ არ არის დაკავშირებული.", level="WARNING")
            return
        sent = 0
        for quote in queryset.filter(telegram_sent_at__isnull=True)[:10]:
            if notify_quote(quote):
                sent += 1
        self.message_user(request, f"გაიგზავნა: {sent}. ერთ ჯერზე მოწმდება მაქსიმუმ 10 მოთხოვნა.")

    list_display = ("id","product_name","customer_name","phone","status","quoted_price","assigned_to","follow_up","telegram_sent_at","created_at")
    list_filter = ("status","assigned_to","follow_up","locale","created_at")
    search_fields = ("customer_name","phone","product_name")
    readonly_fields = ("customer","product","product_name","customer_name","phone","dimensions","quantity","material","thickness","color","details","configuration","locale","created_at","updated_at","telegram_sent_at")
    fields = readonly_fields + ("status","quoted_price","assigned_to","follow_up","staff_note")
    list_select_related = ("customer","product","assigned_to")
    date_hierarchy = "created_at"
    list_editable = ("status", "follow_up")
    def has_add_permission(self, request):
        return False


@admin.register(Customer, site=catalogue_admin)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "request_count", "created_at")
    search_fields = ("name", "phone", "phone_key")
    readonly_fields = ("phone_key", "phone", "created_at")
    def get_queryset(self, request):
        from django.db.models import Count
        return super().get_queryset(request).annotate(total_requests=Count("requests"))
    @admin.display(description="მოთხოვნები", ordering="total_requests")
    def request_count(self, obj):
        return obj.total_requests
    def has_add_permission(self, request):
        return False

from django.conf import settings
from django.urls import reverse
from django.utils.html import format_html, format_html_join
from .models import CraftsmanSurvey

@admin.register(CraftsmanSurvey, site=catalogue_admin)
class CraftsmanSurveyAdmin(admin.ModelAdmin):
    actions = ("create_catalogue_drafts",)

    def has_import_permission(self, request):
        return (not settings.LIMONA_DEV_MODE
                and self.has_view_or_change_permission(request)
                and request.user.has_perms(("store.add_cataloguecategory", "store.add_catalogueproduct")))

    @admin.action(description="კატალოგის მონახაზების შექმნა", permissions=["import"])
    def create_catalogue_drafts(self, request, queryset):
        from .survey_import import import_survey_drafts
        created = skipped = 0
        for survey in queryset.filter(submitted_at__isnull=False):
            added, ignored = import_survey_drafts(survey)
            created += added
            skipped += ignored
        self.message_user(request, f"შეიქმნა {created} მონახაზი; გამოტოვებულია {skipped}. "
                          "აღწერა, ფასები და ზომები გადაამოწმეთ კითხვარში გამოქვეყნებამდე.")

    list_display = ("label", "active", "progress", "draft_saved_at", "submitted_at", "survey_link")
    readonly_fields = ("created_at", "draft_saved_at", "submitted_at", "survey_link", "progress", "answer_summary")
    fields = ("label", "active", "survey_link", "progress", "created_at", "draft_saved_at", "submitted_at", "answer_summary")

    @admin.display(description="ხელოსნის ბმული")
    def survey_link(self, obj):
        if not obj or not obj.pk:
            return "შეინახეთ კითხვარი ბმულის მისაღებად."
        url = settings.PUBLIC_ORIGIN + reverse("craftsman_survey", kwargs={"token":obj.token})
        return format_html('<a href="{}" target="_blank" rel="noopener noreferrer">{}</a>', url, url)

    @admin.display(description="მდგომარეობა")
    def progress(self, obj):
        if obj and obj.submitted_at:
            return "დასრულებულია"
        if obj and obj.draft_saved_at:
            return "შევსების პროცესშია"
        return "ჯერ არ დაწყებულა"

    @admin.display(description="შევსებული პასუხები")
    def answer_summary(self, obj):
        if not obj or not (obj.submitted_at or obj.draft_saved_at):
            return "ჯერ არ შევსებულა"
        from roofing.craftsman_survey import EXTRA, draft_summary
        data = obj.answers if obj.submitted_at else draft_summary(obj.draft.get("values", {}))
        rows = [(p["name"], (p["meter"]+" ₾" if p["meter"] else "—"), (p["piece"]+" ₾" if p["piece"] else "—"), p["note"]) for p in data.get("products", [])]
        table = format_html_join("", "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>", rows)
        extra = [("მასალა", ", ".join(data.get("materials",[]))), ("მომსახურება", ", ".join(data.get("services",[])))] + [(label, data.get(k,"")) for k,label in EXTRA.items()]
        details = format_html_join("", "<p><strong>{}</strong>: {}</p>", ((k,v) for k,v in extra if v))
        return format_html('<table><thead><tr><th>ნაწარმი</th><th>მეტრი</th><th>ცალი</th><th>შენიშვნა</th></tr></thead><tbody>{}</tbody></table>{}', table, details)

from .models import DailyPublicEvent

@admin.register(DailyPublicEvent, site=catalogue_admin)
class DailyPublicEventAdmin(admin.ModelAdmin):
    list_display = ("day", "source", "event", "page", "language", "count")
    list_filter = ("source", "event", "page", "language", "day")
    date_hierarchy = "day"
    readonly_fields = list_display
    actions = None

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(WorkshopVisit, site=catalogue_admin)
class WorkshopVisitAdmin(admin.ModelAdmin):
    list_display = ("created_at", "source", "ordered")
    fields = ("source", "ordered")
    list_filter = ("source", "ordered", "created_at")
    date_hierarchy = "created_at"
    list_editable = ("ordered",)


from .models import McpGrant

@admin.register(McpGrant, site=catalogue_admin)
class McpGrantAdmin(admin.ModelAdmin):
    list_display = ("user", "scopes", "created_at", "access_expires", "refresh_expires", "revoked")
    fields = list_display
    readonly_fields = list_display
    actions = ("revoke_grants",)
    list_filter = ("revoked",)
    def has_module_permission(self, request):
        return request.user.is_superuser
    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser
    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser
    def has_add_permission(self, request):
        return False
    def has_delete_permission(self, request, obj=None):
        return False
    @admin.action(description="MCP წვდომის გაუქმება", permissions=["change"])
    def revoke_grants(self, request, queryset):
        count = queryset.update(revoked=True)
        self.message_user(request, f"გაუქმდა {count} წვდომა.")


from .models import McpWriteAudit

@admin.register(McpWriteAudit, site=catalogue_admin)
class McpWriteAuditAdmin(admin.ModelAdmin):
    list_display = ("created_at","tool","target","grant")
    readonly_fields = list_display
    list_filter = ("tool",)
    def has_module_permission(self, request):
        return request.user.is_superuser
    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser
    def has_change_permission(self, request, obj=None):
        return False
    def has_add_permission(self, request):
        return False
    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(WorkshopOrder, site=catalogue_admin)
class WorkshopOrderAdmin(admin.ModelAdmin):
    list_display = ("id","customer_name","status","due_date","total","paid","balance_display","margin_display","created_at")
    list_filter = ("status","due_date","created_at")
    search_fields = ("customer_name","phone","specification")
    readonly_fields = ("quote","balance_display","margin_display","created_at","updated_at")
    fields = ("customer_name","phone","specification","status","due_date","total","paid","cost","balance_display","margin_display","note","quote","created_at","updated_at")
    date_hierarchy = "created_at"

    @admin.display(description="დარჩენილი გადასახდელი (₾)")
    def balance_display(self, obj):
        return obj.balance if obj else None

    @admin.display(description="საერთო სხვაობა (₾)")
    def margin_display(self, obj):
        return obj.gross_margin if obj else None

    def has_delete_permission(self, request, obj=None):
        return False


from .models import Prospect


@admin.register(Prospect, site=catalogue_admin)
class ProspectAdmin(admin.ModelAdmin):
    list_display = ("company", "project", "source", "location", "stage", "priority", "status", "follow_up", "deadline")
    list_filter = ("status", "priority", "source", "category", "stage", "follow_up", "deadline")
    list_editable = ("priority", "status", "follow_up")
    search_fields = ("company", "project", "source_reference", "location", "contact_name", "phone", "email", "needs")
    date_hierarchy = "created_at"
    readonly_fields = ("created_at", "updated_at")
    list_per_page = 50
    fieldsets = (
        ("კლიენტი და პროექტი", {"fields": ("company", "category", "project", "location", "stage", "needs")}),
        ("წყარო", {"fields": ("source", "source_reference", "source_url", "source_date", "deadline")}),
        ("საკონტაქტო მონაცემები", {"fields": ("contact_name", "phone", "email", "website")}),
        ("გაყიდვები", {"fields": ("priority", "status", "follow_up", "notes", "created_at", "updated_at")}),
    )
