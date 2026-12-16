from django.contrib import admin
from django.contrib.auth.admin import UserAdmin, GroupAdmin
from django.contrib.auth.models import User, Group
from .models import CatalogueCategory, CatalogueProduct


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
