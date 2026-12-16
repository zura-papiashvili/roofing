# Roofing v2

First increment: Georgian default homepage, Russian homepage, stable canonical URLs, reciprocal hreflang, Open Graph, robots.txt, sitemap, isolated CI tests. The confirmed brand is LIMONA (Georgian: ლიმონა; Russian: Лимона), named after the founder’s nickname. Use graphite and lemon accents as the preliminary visual direction. The existing VakhoRoof Facebook URL remains unchanged. Final logo, domain, products, photos, address, and pricing need confirmation.

## Release guard
- Do not merge until production database, storage, dependencies, deployment runtime and legacy checkout are reviewed.
- Set PUBLIC_ORIGIN to the verified HTTPS domain. PUBLIC_INDEXING_ENABLED defaults to false; only enable on the approved production release. Preview never enables indexing on Vercel.
- Do not run production migrations from preview. Use separate preview database/storage and credentials. The CI settings use in-memory SQLite and dummy credentials only.
- Existing catalogue, checkout, blog and private routes are retained as legacy; noindex until reviewed and translated. The old checkout is NOT approved for use: review CSRF, server-side totals, order access tokens, payment verification and currency. Disable real payments before exposing preview.
- db.sqlite3 was tracked publicly; removing it from this branch does not erase Git history. Assess exposure, rotate affected credentials if needed and plan history remediation separately.
- Upgrade Django and Vercel runtime in a separate tested increment.

## Reusable Leline architecture
- Adapt website/seo.py, sitemaps.py, context_processors.py, public_slugs.py, i18n.py and IndexNow scripts to reviewed product translations and new domain.
- Use Product, Organization/LocalBusiness and BreadcrumbList structured data only with verified fields. No invented offers or reviews.
- Adapt MarketingVisitMiddleware, clean_attribution, BookingJourney/BookingJourneyEvent and funnel diagnostics into independent OrderJourney and MarketingVisit models. Track sanitized source, UTM, device, locale, product, stage, errors, timestamps and submitted request ID. No PII in external analytics. Keep retention and access controls.
- GA4 events: view_item, configuration_started, configuration_completed, quote_started, generate_lead (only after successful database save), contact_click. Meta: ViewContent, Lead (saved request), Contact (click). Confirmed sale distinct from quote submission and link clicks.
- Separate GA4 property, Meta Pixel, Clarity project and Search Console property/credentials. Reuse no Leline IDs or data. Clarity off by default; consent and private-field masking before enabling.
- Adapt read-only Search Console MCP tools to new verified property, Georgia default, finalized dates, least permissions. No indexing requests via Google API.
- Independent staff dashboard: funnel, campaign attribution, UTM builder, product/device/locale breakdown, abandoned journeys and failures. Telegram alerts for authorized staff and consented contact flows.
- Next: technical safety and dependency upgrades; product translations, catalogue and real business data; quote configurator; tracking and staff analytics; verified domain and release.
