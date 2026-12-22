from . import calculator_contacts
from . import technical
from django.urls import path
from . import public_seo, quotes, sheet_calculator, craftsman_survey, admin_setup, analytics, mcp_oauth, mcp_api, roof_builder, offers
from store.catalogue_admin import catalogue_admin

urlpatterns = [
    path("calculator-contact/", calculator_contacts.capture, name="calculator_contact"),
    path("staff/", catalogue_admin.admin_view(calculator_contacts.panel), name="calculator_panel"),
    path("admin/technical/", catalogue_admin.admin_view(technical.cards), name="technical_admin"),
    path("workshop/specs/<str:key>/", technical.cards, name="technical_cards"),
    path("offer/<str:token>/", offers.offer_view, name="offer_view"),
    path("offer/<str:token>/pdf/", offers.offer_pdf, name="offer_pdf"),
    path("mcp", mcp_api.mcp, name="limona_mcp"),
    path("mcp/", mcp_api.mcp),
    path(".well-known/oauth-protected-resource", mcp_oauth.protected_resource),
    path(".well-known/oauth-protected-resource/mcp", mcp_oauth.protected_resource),
    path(".well-known/oauth-authorization-server", mcp_oauth.metadata),
    path("mcp/register", mcp_oauth.register),
    path("mcp/authorize", mcp_oauth.authorize),
    path("mcp/token", mcp_oauth.token),
    path("photos/<slug:slug>/", public_seo.photo, name="product_photo"),
    path("gallery-photo/<int:photo_id>/", public_seo.gallery_photo, name="gallery_photo"),
    path("analytics/event/", analytics.track, name="public_analytics"),
    path("admin/setup/", admin_setup.setup, name="admin_setup"),
    path("admin/", catalogue_admin.urls),
    path("survey/<uuid:token>/draft/", craftsman_survey.save_draft, name="craftsman_survey_draft"),
    path("survey/<uuid:token>/", craftsman_survey.survey, name="craftsman_survey"),
    path("robots.txt", public_seo.robots_txt),
    path("sitemap.xml", public_seo.sitemap_xml),
]
for lang, prefix in (("ka", ""), ("ru", "ru/"), ("en", "en/")):
    urlpatterns += [
        path(prefix, public_seo.home, {"lang": lang}, name="home_" + lang),
        path(prefix + "roof-builder/", roof_builder.builder, {"lang": lang}, name="roof_builder_" + lang),
        path(prefix + "calculator/", sheet_calculator.calculator, {"lang": lang}, name="calculator_" + lang),
        path(prefix + "calculator/<slug:slug>/", sheet_calculator.calculator, {"lang": lang}, name="calculator_product_" + lang),
        path(prefix + "quote/", quotes.quote, {"lang": lang}, name="quote_" + lang),
        path(prefix + "quote/<slug:slug>/", quotes.quote, {"lang": lang}, name="quote_product_" + lang),
        path(prefix + "categories/<slug:slug>/", public_seo.category_page, {"lang": lang}, name="category_" + lang),
        path(prefix + "products/", public_seo.catalogue, {"lang": lang}, name="catalogue_" + lang),
        path(prefix + "products/<slug:slug>/", public_seo.product, {"lang": lang}, name="product_" + lang),
    ]

