"""Keep legacy routes unavailable until payment, data and translations are reviewed."""
from django.conf import settings
from django.http import HttpResponseNotFound
from .public_seo import HOME_PATHS


class LegacyRouteGuard:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        public_paths = {*HOME_PATHS.values(), "/robots.txt", "/sitemap.xml"}
        if not settings.LEGACY_ROUTES_ENABLED and request.path_info not in public_paths:
            return HttpResponseNotFound("Not available", content_type="text/plain",
                                        headers={"X-Robots-Tag": "noindex"})
        return self.get_response(request)
