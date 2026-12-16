from django.contrib import admin
from django.contrib.auth.admin import UserAdmin, GroupAdmin
from django.contrib.auth.models import User, Group
from .models import CatalogueCategory, CatalogueProduct, QuoteRequest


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
        ("ტექნიკური მონაცემები", {"fields": ("material", "dimensions", "thickness", "colors", "image_url", "updated_at")}),
    )


@admin.register(QuoteRequest, site=catalogue_admin)
class QuoteAdmin(admin.ModelAdmin):
    list_display = ("id","product_name","customer_name","phone","status","quoted_price","created_at")
    list_filter = ("status","locale","created_at")
    search_fields = ("customer_name","phone","product_name")
    readonly_fields = ("product","product_name","customer_name","phone","dimensions","quantity","material","thickness","color","details","locale","created_at","updated_at")
    fields = readonly_fields + ("status","quoted_price","staff_note")
    def has_add_permission(self, request):
        return False
