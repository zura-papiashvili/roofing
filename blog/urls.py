from django.urls import path
from . import views
from django.contrib.sitemaps.views import sitemap
from .sitemaps import StaticViewSitemap  # Import your sitemaps


sitemaps = {
    "static": StaticViewSitemap,
}

urlpatterns = [
    path("legacy/", views.home, name="legacy_home"),
    path("about/", views.about, name="about"),
    path("contact/", views.contact, name="contact"),
    path("posts/", views.posts, name="posts"),
    path("restricted/", views.restricted_page_view, name="restricted"),
]
