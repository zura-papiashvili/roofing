from django.urls import path
from . import public_seo
from store.catalogue_admin import catalogue_admin

urlpatterns = [
    path("admin/", catalogue_admin.urls),
    path("robots.txt", public_seo.robots_txt),
    path("sitemap.xml", public_seo.sitemap_xml),
]
for lang, prefix in (("ka", ""), ("ru", "ru/"), ("en", "en/")):
    urlpatterns += [
        path(prefix, public_seo.home, {"lang": lang}, name="home_" + lang),
        path(prefix + "products/", public_seo.catalogue, {"lang": lang}, name="catalogue_" + lang),
        path(prefix + "products/<slug:slug>/", public_seo.product, {"lang": lang}, name="product_" + lang),
    ]
