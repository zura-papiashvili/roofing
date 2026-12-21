"""Read-only Google Search Console access for Limona."""
import json
import os
from datetime import date
from urllib.parse import quote, urlsplit

DIMENSIONS = ("query", "page", "date", "country", "device")
SPECS = [
    ("search_console_report", "Google web search clicks, impressions, CTR and position for Limona. Dates are inclusive, Pacific time. Country is ISO alpha-3, e.g. geo.",
     {"start": {"type": "string"}, "end": {"type": "string"},
      "dimension": {"type": "string", "enum": list(DIMENSIONS)},
      "country": {"type": "string"}, "page": {"type": "string"},
      "limit": {"type": "integer", "minimum": 1, "maximum": 500}},
     ["start", "end"]),
    ("inspect_limona_url", "Read Google's indexed version of one https://limona.ge/ URL.",
     {"url": {"type": "string"}}, ["url"]),
]


class SearchError(Exception):
    pass


def checked_url(value):
    if not isinstance(value, str) or not value.startswith("https://limona.ge/"):
        raise ValueError
    if len(value) > 2048 or urlsplit(value).fragment or any(c.isspace() for c in value):
        raise ValueError
    return value


def post(endpoint, body):
    raw = os.environ.get("GSC_SERVICE_ACCOUNT_JSON")
    if not raw:
        raise SearchError("Missing GSC_SERVICE_ACCOUNT_JSON")
    try:
        from google.oauth2.service_account import Credentials
        from google.auth.transport.requests import AuthorizedSession

        info = json.loads(raw)
        info["token_uri"] = "https://oauth2.googleapis.com/token"
        creds = Credentials.from_service_account_info(
            info, scopes=["https://www.googleapis.com/auth/webmasters.readonly"])
        with AuthorizedSession(creds, refresh_timeout=8) as session:
            response = session.post(endpoint, json=body, timeout=12, allow_redirects=False)
            if response.status_code != 200:
                raise SearchError(f"Google Search Console HTTP {response.status_code}. Check API, property access and quota.")
            return response.json()
    except SearchError:
        raise
    except Exception:
        raise SearchError("Search Console unavailable. Check service account configuration and connectivity.") from None


def run(name, args):
    site = os.getenv("GSC_SITE_URL", "sc-domain:limona.ge")
    if site not in ("sc-domain:limona.ge", "https://limona.ge/"):
        raise SearchError("Invalid GSC_SITE_URL")
    if name == "inspect_limona_url":
        return post("https://searchconsole.googleapis.com/v1/urlInspection/index:inspect",
                    {"siteUrl": site, "inspectionUrl": checked_url(args.get("url"))})
    if name != "search_console_report":
        raise ValueError
    start, end = (date.fromisoformat(args.get(key, "")) for key in ("start", "end"))
    dimension = args.get("dimension", "query")
    limit = args.get("limit", 100)
    if start > end or dimension not in DIMENSIONS or type(limit) is not int or not 1 <= limit <= 500:
        raise ValueError
    body = {"startDate": start.isoformat(), "endDate": end.isoformat(),
            "dimensions": [dimension], "rowLimit": limit, "type": "web"}
    filters = []
    if "country" in args:
        code = args["country"]
        if not isinstance(code, str) or len(code) != 3 or not code.isascii() or not code.isalpha():
            raise ValueError
        filters.append({"dimension": "country", "operator": "equals", "expression": code.lower()})
    if "page" in args:
        filters.append({"dimension": "page", "operator": "equals", "expression": checked_url(args["page"])})
    if filters:
        body["dimensionFilterGroups"] = [{"filters": filters}]
    endpoint = "https://www.googleapis.com/webmasters/v3/sites/" + quote(site, safe="") + "/searchAnalytics/query"
    return {"site": site, "request": body, "rows": post(endpoint, body).get("rows", [])}
