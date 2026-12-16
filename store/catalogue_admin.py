from django.contrib import admin
from django.contrib.auth.admin import UserAdmin, GroupAdmin
from django.contrib.auth.models import User, Group
from .models import CatalogueCategory, CatalogueProduct, QuoteRequest, Customer


class LimonaAdmin(admin.AdminSite):
    site_header = "LIMONA — მართვის პანელი"
    site_title = "LIMONA Admin"
    index_title = "პროდუქციის მართვა"
    site_url = "/"


catalogue_admin = LimonaAdmin(name="limona_admin")
catalogue_admin.register(User, UserAdmin)
catalogue_admin.register(Group, GroupAdmin)


@admin.register(CatalogueCategory, site=catalogue_admin)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name_ka", "name_ru", "name_en", "active", "position")
    list_editable = ("active", "position")
    search_fields = ("name_ka", "name_ru", "name_en", "slug")


@admin.register(CatalogueProduct, site=catalogue_admin)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name_ka", "category", "price", "published", "featured", "position")
    list_editable = ("featured", "position")
    search_fields = ("name_ka", "name_ru", "name_en", "slug")
    list_filter = ("published", "featured", "category")
    readonly_fields = ("updated_at",)
    fieldsets = (
        ("ძირითადი ინფორმაცია", {"fields": ("category", "slug", "price", "position", "featured", "published")}),
        ("ქართული", {"fields": ("name_ka", "description_ka")}),
        ("Русский", {"fields": ("name_ru", "description_ru")}),
        ("English", {"fields": ("name_en", "description_en")}),
        ("ზომების კონფიგურატორი", {"fields": ("profile", "dimension_limits"), "description": 'აირჩიეთ ფორმა. სურვილისამებრ მიუთითეთ დიაპაზონები JSON ფორმატით, მაგ. {"a": [20, 300], "length": [500, 3000]}. ყველა ზომა მილიმეტრებშია. ცარიელი დიაპაზონი არ ნიშნავს წარმოების გარანტიას.'}),
        ("ტექნიკური მონაცემები", {"fields": ("material", "dimensions", "thickness", "colors", "image_url", "updated_at")}),
    )


@admin.register(QuoteRequest, site=catalogue_admin)
class QuoteAdmin(admin.ModelAdmin):
    list_display = ("id","product_name","customer_name","phone","status","quoted_price","assigned_to","follow_up","created_at")
    list_filter = ("status","assigned_to","follow_up","locale","created_at")
    search_fields = ("customer_name","phone","product_name")
    readonly_fields = ("customer","product","product_name","customer_name","phone","dimensions","quantity","material","thickness","color","details","configuration","locale","created_at","updated_at")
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
    list_display = ("day", "event", "page", "language", "count")
    list_filter = ("event", "page", "language", "day")
    date_hierarchy = "day"
    readonly_fields = list_display
    actions = None

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
