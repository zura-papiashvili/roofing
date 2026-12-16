# Roofing v2

First increment: Georgian default homepage, Russian homepage, stable canonical URLs, reciprocal hreflang, Open Graph, robots.txt, sitemap, isolated CI tests. The confirmed brand is LIMONA (Georgian: ლიმონა; Russian: Лимона), named after the founder’s nickname. Use graphite and lemon accents as the preliminary visual direction. The existing VakhoRoof Facebook URL remains unchanged. Final logo, domain, products, photos, address, and pricing need confirmation.

## Release guard
- Development project: merge tested increments to main; keep the unfinished site noindex and legacy payment routes disabled. Production is the Vercel deployment target, not a public launch approval.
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

## Database and deployment
- Europe Supabase project, separate PostgreSQL database limona. Start with an empty database; no legacy data import needed.
- As requested, use the existing Europe Supabase postgres login, like Leline. Set DATABASE_URL in Vercel Production with SSL and the session pooler, selecting the limona database (not leline or postgres). The shared postgres role is privileged across databases; application guards reduce accidental cross-database connections but do not provide database-level role isolation. Keep credentials server-side.
- LIMONA_DEV_MODE=true permits a static development landing when DATABASE_URL is absent. No persistence in this mode; indexing stays disabled. After credentials are set and verified, set LIMONA_DEV_MODE=false. Production migrations validate the Vercel project, main branch, configured and connected database and role; preview never migrates.
- Build hook is scripts/vercel_migrate.py, framework django, region fra1, Python 3.12, Git auto-deploy main only. Storage, Stripe and email remain unconfigured until independent integration is set up.

## Catalogue v1
- Georgian default, Russian /ru/, English /en/. One catalogue with required translations in all three languages; drafts and inactive categories excluded from public pages and sitemap.
- New catalogue models and independent authenticated Django admin at /admin/. Old shop and blog URLs removed, old tables retained untouched. Staff login needs a superuser created securely via manage.py createsuperuser against the verified limona database.
- Price optional in GEL, images use verified HTTPS URLs until independent Supabase Storage is configured. No fake products or prices. Technical fields are shared and intended for language-neutral values or codes.
- First-party analytics, quote form/configurator, persistent media uploads and final domain remain next increments. Indexing stays off during development.

## Quote requests
- Localized product-specific and custom quote forms with CSRF, validation, honeypot and session duplicate throttling. Not an online purchase or binding quote. Staff-only management, status, price and notes. No external analytics or notifications containing personal data.
- QUOTE_REQUESTS_ENABLED defaults to false until exposed shared database credentials have been rotated and retention/privacy policy reviewed. Enable only in Vercel Production. Session throttling is basic spam mitigation, not a distributed rate limiter.
