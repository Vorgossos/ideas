"""Check a local page, optionally comparing Pages and testing real browser layouts."""
import argparse
from contextlib import nullcontext
from datetime import date
import json
import re
from pathlib import PurePosixPath
from urllib.parse import quote
from urllib.request import urlopen

from artefact import BASE, ROOT, Document, collect, safe_file, valid_slug
from preview import browser, check_png, serve


def check_head(html, url, image):
    meta = Document(html.decode("utf-8")).metadata
    for key in ("title", "description", "viewport"):
        if len(meta.get(key, [])) != 1 or not meta[key][0].strip():
            raise ValueError(f"Expected exactly one {key}.")
    if not re.search(r"width\s*=\s*device-width", meta["viewport"][0], re.I):
        raise ValueError("Use a responsive viewport.")
    expected = {
        "canonical": url, "og:url": url, "og:type": "website",
        "og:image:width": "1200", "og:image:height": "630",
        "twitter:card": "summary_large_image",
    }
    for name in ("og:", "twitter:"):
        expected[name + "title"] = meta["title"][0]
        expected[name + "description"] = meta["description"][0]
        expected[name + "image"] = url + image
    for key, value in expected.items():
        if meta.get(key) != [value]:
            raise ValueError(f"Missing, duplicate or inconsistent {key} in HTML.")


def check_catalogue():
    seen = set()
    for item in json.loads((ROOT / "catalogue.json").read_text(encoding="utf-8")):
        slug = valid_slug(item["slug"])
        if slug in seen or not item["title"].strip() or not item["description"].strip():
            raise ValueError(f"Duplicate or incomplete listing for {slug}.")
        seen.add(slug)
        date.fromisoformat(item["date"])
        safe_file(ROOT, PurePosixPath(slug, "index.html"))
        if thumb := item.get("thumbnail"):
            safe_file(ROOT / slug, PurePosixPath(thumb))


def check_live(files, url):
    for name, local in files.items():
        link = url if str(name) == "index.html" else url + quote(str(name))
        with urlopen(link, timeout=25) as response:
            if response.status != 200 or response.geturl() != link:
                raise ValueError(f"Unexpected response for {link}")
            mime = response.headers.get_content_type()
            remote = response.read()
        if name.suffix in {".html", ".css", ".js", ".svg", ".json", ".mjs"}:
            remote, local = (data.replace(b"\r\n", b"\n") for data in (remote, local))
        if remote != local:
            raise ValueError(f"Live content differs at {link}. Check the deployment and cache.")
        expected = {".png": "image/png", ".html": "text/html"}.get(name.suffix)
        if expected and mime != expected:
            raise ValueError(f"Unexpected content type {mime} at {link}")
        print("200", link)


def layouts(url):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise ValueError("Optional --browser needs Python Playwright. You can check manually instead.")
    errors = []
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(executable_path=browser())
        for w, h in [(1280, 800), (320, 568), (390, 844), (844, 390)]:
            page = chrome.new_page(viewport={"width": w, "height": h},
                                   is_mobile=w < 1000, has_touch=w < 1000)
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.on("response", lambda r: errors.append(f"{r.status} {r.url}") if r.status >= 400 else None)
            page.on("requestfailed", lambda r: errors.append(f"{r.failure} {r.url}"))
            page.goto(url)
            page.evaluate("document.fonts.ready.then(() => true)")
            page.wait_for_timeout(400)
            if page.evaluate("document.documentElement.scrollWidth") > w + 1:
                errors.append(f"{w}x{h} has horizontal overflow")
            page.close()
            print(f"Checked {w}x{h}")
        chrome.close()
    if errors:
        raise ValueError("\n".join(dict.fromkeys(errors)))


def check(args):
    folder = ROOT / args.slug if args.slug else ROOT
    url = BASE + (args.slug + "/" if args.slug else "")
    image = "preview.png" if args.slug else "assets/preview.png"
    files = collect(folder / "index.html", [image, *args.include])
    check_head(files[PurePosixPath("index.html")], url, image)
    check_png(files[PurePosixPath(image)])
    check_catalogue()
    if args.live:
        check_live(files, url)
    if args.browser:
        with nullcontext(url) if args.live else serve(folder) as address:
            layouts(address)
    print(f"OK ({'live' if args.live else 'local'}) {url}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("slug", nargs="?", type=valid_slug, help="omit for homepage")
    parser.add_argument("--live", action="store_true", help="compare public files to this checkout")
    parser.add_argument("--browser", action="store_true", help="optional Playwright layout and error checks")
    parser.add_argument("--include", action="append", default=[], metavar="FILE")
    try:
        check(parser.parse_args())
    except (ValueError, KeyError, OSError) as exc:
        parser.error(str(exc))
