#!/usr/bin/env python3
"""Static checks for the Jigfinch site.

Checks every HTML, CSS and text file under site/:
  * resources (stylesheets, scripts, images, frames, media, fonts) load only from
    relative paths inside the site, never from another host;
  * forms post only to the addresses in ALLOWED_FORM_ACTIONS (nothing is sent
    before the visitor presses submit, but the destination is still reviewed);
  * internal links and #fragments resolve to files and ids that exist;
  * each page declares lang, title, viewport and description;
  * the header and footer match the home page on every page;
  * only the e-mail addresses in ALLOWED_EMAILS appear;
  * placeholders (class "placeholder" or data-placeholder) and the word "draft"
    appear nowhere, except the links still to be filled on the closed-test page
    (RECRUIT_PAGE), which are listed; --release fails while any of those remain;
  * no Google Play store link or badge: the only play.google.com links allowed
    are the closed-test join links (/apps/testing/) on RECRUIT_PAGE;
  * only the pages in NOINDEX_PAGES carry robots noindex, and they must;
  * sitemap.xml lists existing, indexable pages, and robots.txt points to it;
  * the image weight of each page (img and video posters) is printed.

Usage: python tools/check_site.py [--release]
Exit code 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import argparse
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"

# Attributes that make the browser fetch something as soon as the page loads.
RESOURCE_ATTRS = {
    ("link", "href"), ("script", "src"), ("img", "src"), ("img", "srcset"),
    ("source", "src"), ("source", "srcset"), ("iframe", "src"), ("video", "src"),
    ("video", "poster"), ("audio", "src"), ("track", "src"), ("embed", "src"),
    ("object", "data"), ("input", "src"), ("image", "href"), ("use", "href"),
}
# Pages that are allowed to use a root-relative link (served at any depth).
ROOT_LINK_OK = {"404.html"}
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
# The only addresses the site may publish (hello@ for general contact, support@ for app support).
ALLOWED_EMAILS = {"hello@jigfinch.com", "support@jigfinch.com"}
# The only external addresses a form may post to: the Buttondown list behind the reply form
# on the Automations page (plain HTML form, no script from the service; see the privacy notice).
ALLOWED_FORM_ACTIONS = {"https://buttondown.com/api/emails/embed-subscribe/jigfinch"}
CSS_URL_RE = re.compile(r"url\(\s*(['\"]?)(.*?)\1\s*\)|@import\s+(['\"])(.*?)\3", re.I)
# The closed-test recruiting page: not in the navigation, noindex, and the only page that may
# still hold placeholders (the group and join links appear when the test opens).
RECRUIT_PAGE = "test/index.html"
NOINDEX_PAGES = {"404.html", RECRUIT_PAGE}
# Pages without a navigation item of their own.
NO_NAV_ITEM = {"index.html", RECRUIT_PAGE}
SITE_URL = "https://jigfinch.com/"
DRAFT_RE = re.compile(r"\bdrafts?\b", re.I)
PLACEHOLDER_CLASS_RE = re.compile(r'class="(?:[^"]*\s)?placeholder(?:\s[^"]*)?"')
BADGE_RE = re.compile(r"google[\s_-]*play", re.I)


class Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.resources: list[tuple[str, str, str]] = []
        self.anchors: list[str] = []
        self.ids: set[str] = set()
        self.lang = None
        self.title = ""
        self.meta: dict[str, str] = {}
        self.inline_styles: list[str] = []
        self.inline_scripts = 0
        self.placeholders: list[str] = []
        self.images: list[str] = []
        self.badges: list[str] = []
        self._in_title = False
        self._in_style = False
        self._in_script = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.add(a["id"])
        if tag == "a" and "name" in a:
            self.ids.add(a["name"])
        if tag == "html":
            self.lang = a.get("lang")
        if tag == "title":
            self._in_title = True
        if tag == "style":
            self._in_style = True
        if tag == "script":
            if "src" not in a:
                self._in_script = True
                self.inline_scripts += 1
        if tag == "meta":
            key = a.get("name") or a.get("http-equiv")
            if key:
                self.meta[key.lower()] = a.get("content", "")
        if "style" in a:
            self.inline_styles.append(a["style"])
        if "data-placeholder" in a:
            self.placeholders.append(a["data-placeholder"])
        if tag == "img":
            if a.get("src"):
                self.images.append(a["src"])
            if a.get("srcset"):
                self.images.extend(srcset_urls(a["srcset"]))
            if BADGE_RE.search(a.get("alt") or "") or BADGE_RE.search(a.get("src") or ""):
                self.badges.append(a.get("src") or "")
        if tag == "video" and a.get("poster"):
            self.images.append(a["poster"])
        for name, value in attrs:
            if value is None:
                continue
            if (tag, name) in RESOURCE_ATTRS or (name == "xlink:href" and tag in ("image", "use")):
                self.resources.append((tag, name, value))
            elif tag == "a" and name == "href":
                self.anchors.append(value)
            elif tag == "form" and name == "action":
                self.resources.append((tag, name, value))

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag == "style":
            self._in_style = False
        if tag == "script":
            self._in_script = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._in_style:
            self.inline_styles.append(data)


def is_external(url: str) -> bool:
    parts = urlsplit(url)
    return bool(parts.scheme and parts.scheme not in ("data",)) or url.startswith("//")


def is_play(url: str) -> bool:
    parts = urlsplit(url)
    return parts.scheme == "market" or (parts.hostname or "").lower() in ("play.google.com", "market.android.com")


def srcset_urls(value: str) -> list[str]:
    return [item.strip().split()[0] for item in value.split(",") if item.strip()]


def resolve(page: Path, url: str) -> tuple[Path | None, str]:
    parts = urlsplit(url)
    path = unquote(parts.path)
    if not path:
        target = page
    elif path.startswith("/"):
        target = SITE / path.lstrip("/")
    else:
        target = (page.parent / path)
    if path.endswith("/") or (target.exists() and target.is_dir()):
        target = target / "index.html"
    try:
        target = target.resolve()
        target.relative_to(SITE.resolve())
    except ValueError:
        return None, parts.fragment
    return target, parts.fragment


def normalize_chrome(block: str) -> str:
    block = block.replace(' aria-current="page"', "")
    block = re.sub(r'(href|src)="(?:\.\./)+', r'\1="', block)
    block = re.sub(r'(href|src)="\./"', r'\1=""', block)
    return re.sub(r"\s+", " ", block).strip()


def extract(html: str, tag: str, cls: str) -> str:
    m = re.search(r'<%s class="%s">.*?</%s>' % (tag, cls, tag), html, re.S)
    return m.group(0) if m else ""


def check_css_text(where: str, text: str, errors: list[str]) -> None:
    for m in CSS_URL_RE.finditer(text):
        url = (m.group(2) or m.group(4) or "").strip()
        if url and is_external(url) and not url.startswith("data:"):
            errors.append(f"{where}: CSS loads an external resource: {url}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--release", action="store_true", help="fail while any placeholder remains")
    args = ap.parse_args()

    errors: list[str] = []
    notes: list[str] = []
    pages: dict[Path, Page] = {}
    html_files = sorted(SITE.rglob("*.html"))
    for f in html_files:
        p = Page()
        p.feed(f.read_text(encoding="utf-8"))
        pages[f.resolve()] = p

    home = (SITE / "index.html").resolve()
    home_html = home.read_text(encoding="utf-8")
    home_header = normalize_chrome(extract(home_html, "header", "site-header"))
    home_footer = normalize_chrome(extract(home_html, "footer", "site-footer"))
    external_links: set[str] = set()
    placeholder_total: dict[str, int] = {}
    image_weight: dict[str, tuple[int, int]] = {}

    for f in html_files:
        rel = f.relative_to(SITE).as_posix()
        p = pages[f.resolve()]
        html = f.read_text(encoding="utf-8")
        if p.lang != "en":
            errors.append(f"{rel}: <html lang> is {p.lang!r}, expected 'en'")
        if not p.title.strip():
            errors.append(f"{rel}: missing <title>")
        if "viewport" not in p.meta:
            errors.append(f"{rel}: missing meta viewport")
        if rel != "404.html" and not p.meta.get("description"):
            errors.append(f"{rel}: missing meta description")
        if 'http-equiv="refresh"' in html.lower():
            errors.append(f"{rel}: meta refresh is not allowed")
        for tag, name, value in p.resources:
            if tag == "form" and value in ALLOWED_FORM_ACTIONS:
                continue
            if tag == "form" and is_external(value):
                errors.append(f"{rel}: <form action> posts to an address that is not on the allow list: {value}")
                continue
            urls = srcset_urls(value) if name == "srcset" else [value]
            for url in urls:
                if is_external(url):
                    errors.append(f"{rel}: <{tag} {name}> loads from another host: {url}")
                    continue
                if url.startswith("data:"):
                    continue
                if url.startswith("/") and rel not in ROOT_LINK_OK:
                    errors.append(f"{rel}: <{tag} {name}> uses a root-relative path (breaks under /<repo>/): {url}")
                target, _ = resolve(f, url)
                if target is None or not target.exists():
                    errors.append(f"{rel}: <{tag} {name}> points to a missing file: {url}")
        for url in p.anchors:
            if url.startswith("mailto:"):
                if url[len("mailto:"):] not in ALLOWED_EMAILS:
                    errors.append(f"{rel}: mailto link to an address that is not on the allow list: {url!r}")
                continue
            if url.startswith("tel:"):
                errors.append(f"{rel}: phone link {url!r} is not allowed")
                continue
            if is_play(url):
                if not (rel == RECRUIT_PAGE and urlsplit(url).path.startswith("/apps/testing/")):
                    errors.append(f"{rel}: Google Play link is not allowed (no store links or badges): {url}")
                else:
                    external_links.add(url)
                continue
            if is_external(url):
                external_links.add(url)
                continue
            if url.startswith("/") and rel not in ROOT_LINK_OK:
                errors.append(f"{rel}: link uses a root-relative path (breaks under /<repo>/): {url}")
                continue
            if rel in ROOT_LINK_OK and url.startswith("/"):
                continue
            target, frag = resolve(f, url)
            if target is None or not target.exists():
                errors.append(f"{rel}: broken link: {url}")
                continue
            if frag and target.suffix == ".html":
                tp = pages.get(target)
                if tp is None or frag not in tp.ids:
                    errors.append(f"{rel}: link to missing #{frag}: {url}")
        for style in p.inline_styles:
            check_css_text(rel + " (inline style)", style, errors)
        if p.inline_scripts and rel not in ROOT_LINK_OK:
            notes.append(f"{rel}: has {p.inline_scripts} inline script(s)")
        if rel != "404.html":
            if normalize_chrome(extract(html, "header", "site-header")) != home_header:
                errors.append(f"{rel}: header differs from the home page")
            if normalize_chrome(extract(html, "footer", "site-footer")) != home_footer:
                errors.append(f"{rel}: footer differs from the home page")
            if 'aria-current="page"' not in html and rel not in NO_NAV_ITEM and not rel.startswith("privacy/"):
                errors.append(f"{rel}: no nav item marked aria-current")
        robots = p.meta.get("robots", "").lower()
        if rel in NOINDEX_PAGES and "noindex" not in robots:
            errors.append(f"{rel}: must carry <meta name=\"robots\" content=\"noindex\">")
        if rel not in NOINDEX_PAGES and "noindex" in robots:
            errors.append(f"{rel}: robots noindex on a public page")
        for src in p.badges:
            errors.append(f"{rel}: Google Play badge or image is not allowed: {src}")
        if "play.google.com/store" in html or "market://" in html:
            errors.append(f"{rel}: mentions a Google Play store address")
        for m in DRAFT_RE.finditer(html):
            errors.append(f"{rel}: the word {m.group(0)!r} appears (no drafts on the published site)")
        marked = len(PLACEHOLDER_CLASS_RE.findall(html))
        if rel == RECRUIT_PAGE:
            if marked != len(p.placeholders):
                errors.append(f"{rel}: {marked} placeholder span(s) but {len(p.placeholders)} data-placeholder name(s)")
        elif marked or p.placeholders:
            errors.append(f"{rel}: placeholder(s) outside {RECRUIT_PAGE}: {', '.join(p.placeholders) or marked}")
        for name in p.placeholders:
            placeholder_total[name] = placeholder_total.get(name, 0) + 1
        seen: set[Path] = set()
        for url in p.images:
            if is_external(url) or url.startswith("data:"):
                continue
            target, _ = resolve(f, url)
            if target is not None and target.exists():
                seen.add(target)
        image_weight[rel] = (len(seen), sum(t.stat().st_size for t in seen))

    for f in sorted(SITE.rglob("*")):
        if not f.is_file():
            continue
        rel = f.relative_to(SITE).as_posix()
        if f.suffix.lower() in (".html", ".css", ".txt", ".svg", ".xml", ".json", ".md"):
            text = f.read_text(encoding="utf-8", errors="replace")
            for m in EMAIL_RE.finditer(text):
                if m.group(0) not in ALLOWED_EMAILS:
                    errors.append(f"{rel}: e-mail address that is not on the allow list: {m.group(0)}")
            if any(ord(ch) > 127 for ch in text):
                bad = sorted({ch for ch in text if ord(ch) > 127})
                errors.append(f"{rel}: non-ASCII characters {bad!r} (use HTML entities or ASCII)")
        if f.suffix.lower() in (".css", ".svg"):
            check_css_text(rel, f.read_text(encoding="utf-8"), errors)
            if f.suffix.lower() == ".svg" and re.search(r'(?:href|xlink:href)="(?:https?:)?//', f.read_text(encoding="utf-8")):
                errors.append(f"{rel}: SVG references an external resource")

    sitemap = SITE / "sitemap.xml"
    listed: set[str] = set()
    if sitemap.exists():
        for loc in re.findall(r"<loc>(.*?)</loc>", sitemap.read_text(encoding="utf-8")):
            if not loc.startswith(SITE_URL):
                errors.append(f"sitemap.xml: {loc} is not on {SITE_URL}")
                continue
            path = loc[len(SITE_URL):]
            rel = (path + "index.html") if (not path or path.endswith("/")) else path
            if not (SITE / rel).exists():
                errors.append(f"sitemap.xml: {loc} has no page")
            elif rel in NOINDEX_PAGES:
                errors.append(f"sitemap.xml: lists the noindex page {loc}")
            listed.add(rel)
        for f in html_files:
            rel = f.relative_to(SITE).as_posix()
            if rel not in NOINDEX_PAGES and rel not in listed:
                errors.append(f"sitemap.xml: does not list {rel}")
        robots_txt = (SITE / "robots.txt").read_text(encoding="utf-8") if (SITE / "robots.txt").exists() else ""
        if f"Sitemap: {SITE_URL}sitemap.xml" not in robots_txt:
            errors.append("robots.txt: no 'Sitemap:' line for sitemap.xml")
    else:
        errors.append("sitemap.xml is missing")

    total = sum(placeholder_total.values())
    print(f"Checked {len(html_files)} HTML pages under {SITE.relative_to(ROOT).as_posix()}/")
    print("Image weight per page (img and video posters, each file counted once):")
    for rel, (count, size) in sorted(image_weight.items()):
        print(f"  {rel:<32} {count:>3} file(s) {size / 1024:>8.1f} KB")
    if external_links:
        print(f"Outbound links (not loaded with the page): {len(external_links)}")
        for url in sorted(external_links):
            print(f"  {url}")
    print(f"Links still to be filled on {RECRUIT_PAGE}: " + (", ".join(f"{k} x{v}" for k, v in sorted(placeholder_total.items())) or "none"))
    for n in notes:
        print(f"note: {n}")
    if args.release and total:
        errors.append(f"{total} placeholder(s) remain; fill them in before release")
    for e in errors:
        print(f"FAIL {e}")
    print("RESULT: " + ("PASS" if not errors else f"FAIL ({len(errors)} problem(s))"))
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
