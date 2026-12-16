from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.i18n import set_language

from . import public_seo

urlpatterns = [
    path("admin/", admin.site.urls),
    path("robots.txt", public_seo.robots_txt, name="robots_txt"),
    path("sitemap.xml", public_seo.sitemap_xml, name="sitemap"),
    path("", include("blog.urls")),
    path("store/", include("store.urls")),
    path("set-language/", set_language, name="set_language"),
]
urlpatterns += i18n_patterns(
    path("", public_seo.home, name="home"),
    prefix_default_language=False,
)
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
