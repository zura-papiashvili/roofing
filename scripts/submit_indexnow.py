#!/usr/bin/env python3
"""Submit all sitemap URLs for limona.ge to IndexNow (Bing, Yandex, Naver, Seznam)."""
import argparse
import json
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

HOST = "limona.ge"
INDEXNOW_KEY = "abbee470c538176fa73b32611c4511ba"
KEY_LOCATION = f"https://{HOST}/{INDEXNOW_KEY}.txt"
SITEMAP_URL = f"https://{HOST}/sitemap.xml"
ENDPOINT = "https://api.indexnow.org/indexnow"
SITEMAP_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}loc"


def fetch_sitemap_urls(sitemap_url):
    req = urllib.request.Request(sitemap_url, headers={"User-Agent": "limona-indexnow/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        xml_bytes = resp.read()
    root = ET.fromstring(xml_bytes)
    urls = [el.text.strip() for el in root.findall(f".//{SITEMAP_NS}") if el.text and el.text.strip()]
    return list(dict.fromkeys(urls))


def submit_urls(urls, dry_run=False):
    payload = {
        "host": HOST,
        "key": INDEXNOW_KEY,
        "keyLocation": KEY_LOCATION,
        "urlList": urls,
    }
    if dry_run:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        ENDPOINT,
        data=data,
        method="POST",
        headers={"Content-Type": "application/json; charset=utf-8"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read().decode("utf-8", "replace")
            print(f"IndexNow HTTP {resp.status}: submitted {len(urls)} URLs. {body}".strip())
            return resp.status
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        print(f"IndexNow HTTP {exc.code}: {body}", file=sys.stderr)
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="Submit limona.ge sitemap URLs to IndexNow.")
    parser.add_argument("--sitemap", default=SITEMAP_URL, help="Sitemap XML URL")
    parser.add_argument("--dry-run", action="store_true", help="Print payload without submitting")
    args = parser.parse_args()

    urls = fetch_sitemap_urls(args.sitemap)
    if not urls:
        print("No URLs found in sitemap.", file=sys.stderr)
        sys.exit(1)
    print(f"Found {len(urls)} URLs in {args.sitemap}")
    submit_urls(urls, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
