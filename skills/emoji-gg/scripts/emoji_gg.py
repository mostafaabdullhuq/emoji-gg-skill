#!/usr/bin/env python3
"""emoji-gg skill CLI: search, preview, and download stickers/emojis/packs from emoji.gg.

Standard library only (Python 3.9+). Pillow is optional and only used for
resizing / platform presets / image verification details.

Verified against emoji.gg on 2026-12-07. See references/endpoints.md.
Polite by design: on-disk cache, request delay, bounded retries, download caps.
It never bypasses login-gated features (official pack ZIP, marketplace, collections).
"""
from __future__ import annotations

import argparse
import hashlib
import html as html_mod
import http.client
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

VERSION = "1.0.0"
BASE = "https://emoji.gg"
CDN_HOSTS = {"cdn3.emoji.gg", "cdn.emoji.gg", "emoji.gg"}
UA = f"Mozilla/5.0 (compatible; emoji-gg-skill/{VERSION}; +{BASE}/developer)"
SORTS = ("recent", "downloads", "oldest", "verified", "animated")
# preset -> (square size or None, max bytes or None, output format or None, label)
PRESETS = {
    "original": (None, None, None, "Original file as published"),
    "discord-emoji": (128, 256 * 1024, None, "Discord custom emoji (128x128, <=256 KB)"),
    "discord-sticker": (320, 512 * 1024, None, "Discord sticker (320x320, <=512 KB)"),
    "slack": (128, 128 * 1024, None, "Slack custom emoji (128x128, <=128 KB)"),
    "telegram": (512, None, "png", "Telegram sticker (512x512 PNG; animated needs WEBM/TGS, not converted)"),
    "whatsapp": (512, 500 * 1024, "webp", "WhatsApp sticker (512x512 WEBP)"),
    "twitch": (112, None, "png", "Twitch emote (112x112 PNG)"),
    "web": (256, None, None, "Web/app asset (256x256, original format)"),
}


class SkillError(Exception):
    pass


# --------------------------------------------------------------------------- HTTP
class Client:
    def __init__(self, cache_dir: Path, delay: float = 0.8, timeout: int = 25, use_cache: bool = True):
        self.cache_dir = cache_dir
        self.delay = delay
        self.timeout = timeout
        self.use_cache = use_cache
        self._last = 0.0
        if use_cache:
            cache_dir.mkdir(parents=True, exist_ok=True)

    def _cache_path(self, key: str) -> Path:
        return self.cache_dir / (hashlib.sha256(key.encode()).hexdigest() + ".cache")

    def get(self, url: str, ttl: int = 6 * 3600, data: bytes | None = None) -> bytes:
        key = url + ("|" + data.decode("utf-8", "ignore") if data else "")
        cp = self._cache_path(key)
        if self.use_cache and cp.exists() and (time.time() - cp.stat().st_mtime) < ttl:
            return cp.read_bytes()
        last_err: Exception | None = None
        for attempt in range(3):
            wait = self.delay - (time.time() - self._last)
            if wait > 0:
                time.sleep(wait)
            headers = {"User-Agent": UA, "Accept": "text/html,application/json;q=0.9,*/*;q=0.5",
                       "Accept-Encoding": "identity", "Connection": "close"}
            if data:
                headers["Content-Type"] = "application/x-www-form-urlencoded"
            req = urllib.request.Request(url, headers=headers, data=data)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    try:
                        body = r.read()
                    except http.client.IncompleteRead as e:
                        # emoji.gg sometimes closes the connection early; the partial
                        # body is usually the complete page. Accept it when it looks whole.
                        body = e.partial or b""
                        if len(body) < 1000 or (b"</html>" not in body.lower() and not body.rstrip().endswith((b"]", b"}"))):
                            raise
                    self._last = time.time()
                    if self.use_cache:
                        cp.write_bytes(body)
                    return body
            except urllib.error.HTTPError as e:
                last_err = e
                self._last = time.time()
                if e.code == 429:
                    retry = e.headers.get("Retry-After") if e.headers else None
                    time.sleep(float(retry) if retry and str(retry).isdigit() else 5 * (attempt + 1))
                    continue
                if e.code in (500, 502, 503, 504) and attempt < 2:
                    time.sleep(2 * (attempt + 1))
                    continue
                raise SkillError(f"HTTP {e.code} for {url}") from e
            except Exception as e:  # connection drops happen on this site; back off and retry
                last_err = e
                self._last = time.time()
                if attempt < 2:
                    time.sleep(2 * (attempt + 1))
                    continue
                body = self._curl_get(url, data)
                if body:
                    if self.use_cache:
                        cp.write_bytes(body)
                    return body
                raise SkillError(
                    f"Could not reach {url} ({e}). The site may be rate-limiting; "
                    "wait a minute, keep --delay at 0.8 or higher, or open the URL in a browser."
                ) from e
        raise SkillError(f"Failed after retries: {url} ({last_err})")

    def _curl_get(self, url: str, data: bytes | None = None) -> bytes | None:
        """Fallback via system curl (present on macOS/Linux/Windows 10+)."""
        curl = shutil.which("curl")
        if not curl:
            return None
        cmd = [curl, "-sS", "--http1.1", "-L", "--max-time", str(self.timeout),
               "-A", UA, "-H", "Accept: text/html,application/json;q=0.9,*/*;q=0.5"]
        if data:
            cmd += ["-H", "Content-Type: application/x-www-form-urlencoded", "--data-binary", data.decode("utf-8", "ignore")]
        cmd.append(url)
        try:
            out = subprocess.run(cmd, capture_output=True, timeout=self.timeout + 10)
            self._last = time.time()
            return out.stdout if out.returncode == 0 and out.stdout else None
        except Exception:
            return None

    def get_text(self, url: str, ttl: int = 6 * 3600, data: bytes | None = None) -> str:
        return self.get(url, ttl=ttl, data=data).decode("utf-8", "ignore")

    def get_json(self, url: str, ttl: int = 24 * 3600):
        return json.loads(self.get_text(url, ttl=ttl))


def default_cache_dir() -> Path:
    env = os.environ.get("EMOJI_GG_CACHE")
    if env:
        return Path(env)
    home = Path.home()
    if sys.platform == "darwin":
        return home / "Library" / "Caches" / "emoji-gg-skill"
    return home / ".cache" / "emoji-gg-skill"


# --------------------------------------------------------------------------- helpers
def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s or "emoji"


def platform_name(name: str) -> str:
    """Discord/Slack-safe name: lowercase, [a-z0-9_], max 32 chars."""
    s = re.sub(r"[^a-z0-9_]+", "_", name.lower()).strip("_")[:32].strip("_")
    return s or "emoji"


def parse_count(raw: str | None) -> int | None:
    if not raw:
        return None
    raw = raw.strip().replace(",", "")
    m = re.match(r"^([\d.]+)\s*([KkMm]?)$", raw)
    if not m:
        return None
    n = float(m.group(1))
    mult = {"": 1, "k": 1_000, "m": 1_000_000}[m.group(2).lower()]
    return int(n * mult)


def clean_text(fragment: str) -> str:
    return re.sub(r"\s+", " ", html_mod.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def item_base(type_: str, slug: str, image_url: str) -> dict:
    m = re.match(r"^(\d+)[-_](.+)$", slug)
    name_guess = (m.group(2) if m else slug).replace("-", " ").replace("_", " ")
    fmt = image_url.rsplit(".", 1)[-1].split("?")[0].lower() if "." in image_url else ""
    singular = {"emoji": "emoji", "sticker": "sticker", "pack": "pack"}[type_]
    return {
        "type": type_,
        "name": name_guess,
        "slug": slug,
        "id": int(m.group(1)) if m else None,
        "page_url": f"{BASE}/{singular}/{slug}",
        "image_url": image_url,
        "format": fmt,
        "animated": fmt == "gif",
        "downloads": None,
        "author": None,
        "author_url": None,
        "category": None,
        "tags": [],
        "license": None,
        "license_text": None,
        "dimensions": None,
        "file_size": None,
        "bot_command": None,
        "source": None,
    }


def enrich_names(item: dict) -> dict:
    name = item.get("name") or item["slug"]
    item["discord_name"] = platform_name(name)
    item["slack_name"] = platform_name(name)
    item["markdown"] = f"[![{name}]({item['image_url']})]({item['page_url']})"
    item["html"] = f'<a href="{item["page_url"]}"><img src="{item["image_url"]}" width="64" height="64" alt="{html_mod.escape(name)}"></a>'
    if not item.get("bot_command") and item["type"] in ("emoji", "sticker"):
        if item["type"] == "emoji":
            item["bot_command"] = f"/add type:emoji id:{item['format']}:{item['slug']}"
        else:
            item["bot_command"] = f"/add type:sticker id:{item['slug']}"
    return item


# --------------------------------------------------------------------------- parsing
CARD_IMG = re.compile(
    r'<img[^>]+data-src="(?P<src>https://cdn3\.emoji\.gg/(?P<kind>emojis|stickers)/(?P<file>[^"]+))"[^>]+alt="(?P<alt>[^"]*)"',
    re.I,
)
DETAIL_HREF = re.compile(r'href="(?:https://emoji\.gg)?/(?P<kind>emoji|sticker)/(?P<slug>[0-9]+[^"/]*)"')
BADGE_FMT = re.compile(r'item-badge-left">\.(\w+)</span>')
BADGE_DL = re.compile(r'fa-download[^>]*></i>\s*([\d.,]+\s*[KkMm]?)')
PACK_HREF = re.compile(r'href="(?:https://emoji\.gg)?/pack/(?P<slug>[0-9]+[^"/]*)"')
PACK_TITLE = re.compile(r'/pack/(?P<slug>[0-9]+[^"/]*)" class="[^"]*eg-card-title"[^>]*>(?P<title>.*?)</a>', re.S)
PACK_CREATOR = re.compile(r'eg-card-creator">\s*—?\s*:?\s*(?P<author>.*?)</span>', re.S)
PACK_MOSAIC = re.compile(r'eg-pack-mosaic.*?</div>', re.S)
MOSAIC_IMG = re.compile(r'src="(https://cdn3\.emoji\.gg/emojis/[^"]+)"')


def parse_listing(page: str, type_: str) -> list[dict]:
    """Parse emoji/sticker listing or search cards."""
    kind = "emojis" if type_ == "emoji" else "stickers"
    items: list[dict] = []
    seen: set[str] = set()
    for m in CARD_IMG.finditer(page):
        if m.group("kind") != kind:
            continue
        window = page[max(0, m.start() - 1400): m.start() + 400]
        hrefs = DETAIL_HREF.findall(window)
        file_ = m.group("file")
        slug = file_.rsplit(".", 1)[0]
        # Prefer the detail href whose slug matches the CDN filename.
        for hkind, hslug in hrefs:
            if hslug == slug:
                break
        else:
            if hrefs:
                slug = hrefs[-1][1]
        if slug in seen:
            continue
        seen.add(slug)
        item = item_base(type_, slug, m.group("src"))
        alt = html_mod.unescape(m.group("alt")).strip()
        alt = re.sub(r"\s+(Emoji|Sticker)$", "", alt)
        if alt:
            item["name"] = alt
        before = page[max(0, m.start() - 1400): m.start()]
        fm_matches = BADGE_FMT.findall(before)
        if fm_matches:
            item["format"] = fm_matches[-1].lower()
            item["animated"] = item["format"] == "gif"
        dl_matches = BADGE_DL.findall(before)
        if dl_matches:
            item["downloads"] = parse_count(dl_matches[-1])
        items.append(enrich_names(item))
    return items


def parse_pack_listing(page: str) -> list[dict]:
    items: list[dict] = []
    seen: set[str] = set()
    titles = {m.group("slug"): clean_text(m.group("title")) for m in PACK_TITLE.finditer(page)}
    # Walk card by card so mosaic/downloads attach to the right pack.
    chunks = re.split(r'(?=<div class="card asset-card eg-card eg-card-pack">)', page)
    for chunk in chunks:
        href = PACK_HREF.search(chunk)
        if not href:
            continue
        slug = href.group("slug")
        if slug in seen:
            continue
        seen.add(slug)
        mosaic = PACK_MOSAIC.search(chunk)
        previews = MOSAIC_IMG.findall(mosaic.group(0)) if mosaic else []
        item = item_base("pack", slug, previews[0] if previews else "")
        item["name"] = titles.get(slug) or item["name"]
        item["preview_images"] = previews
        item["format"] = "zip"
        item["animated"] = any(p.lower().endswith(".gif") for p in previews)
        cr = PACK_CREATOR.search(chunk)
        if cr:
            item["author"] = clean_text(cr.group("author")) or None
        dl = BADGE_DL.search(chunk)
        if dl:
            item["downloads"] = parse_count(dl.group(1))
        items.append(enrich_names(item))
    return items


META_PAIR = re.compile(r'eg-meta-label">([^<]+)</span><span class="eg-meta-value">\s*([^<]*?)\s*</span>')
DL_ANCHOR = re.compile(
    r'class="[^"]*item-click download"[^>]*data-id="(?P<internal>\d+)"[^>]*data-type="(?P<type>[^"]+)"[^>]*data-image="(?P<image>[^"]+)"[^>]*data-name="(?P<name>[^"]+)"',
    re.S,
)
TAG_BADGE = re.compile(r'href="(?:https://emoji\.gg)?/(?:emojis|stickers|packs)/([a-z0-9][a-z0-9\-]*)" class="eg-badge eg-bg-primary')
H1 = re.compile(r'<h1[^>]*>(.*?)</h1>', re.S)
OG = lambda prop: re.compile(rf'property="og:{prop}" content="([^"]*)"')
AUTHOR_LINK = re.compile(r'href="(?:https://emoji\.gg)?/user/([^"]+)"')
BOT_CMD = re.compile(r'id="discord-bot-slash" value=\'([^\']+)\'')


def parse_detail(page: str, type_: str, slug_hint: str = "") -> dict:
    anchor = DL_ANCHOR.search(page)
    og_img = OG("image").search(page)
    image = anchor.group("image") if anchor else (og_img.group(1) if og_img else "")
    slug = anchor.group("name") if anchor else slug_hint
    if not slug and image:
        slug = image.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    item = item_base(type_, slug, image)
    h1 = H1.search(page)
    if h1:
        name = clean_text(h1.group(1))
        name = re.sub(r"\s+Discord (Emoji|Sticker)$", "", name)
        name = re.sub(r"\s+Emoji Pack$", "", name)
        if name:
            item["name"] = name
    meta = {k.strip(): v.strip() for k, v in META_PAIR.findall(page)}
    if meta.get("Downloads"):
        item["downloads"] = parse_count(meta["Downloads"])
    if meta.get("Dimensions"):
        item["dimensions"] = meta["Dimensions"]
    if meta.get("File Size"):
        item["file_size"] = meta["File Size"]
    if meta.get("Filetype") and "/" in meta["Filetype"]:
        item["format"] = meta["Filetype"].split("/")[-1].lower()
        item["animated"] = item["format"] == "gif"
    if meta.get("Category"):
        item["category"] = meta["Category"]
    if meta.get("Emojis"):
        try:
            item["amount"] = int(meta["Emojis"])
        except ValueError:
            pass
    tags = []
    for t in TAG_BADGE.findall(page):
        if t not in tags:
            tags.append(t)
    item["tags"] = tags
    author = AUTHOR_LINK.search(page)
    if author:
        item["author_url"] = f"{BASE}/user/{author.group(1)}"
    # Author display name sits in the user card heading; og:description carries "by <name>".
    og_desc = OG("description").search(page)
    if og_desc:
        m = re.search(r"\bby ([^.;]+)[.;]", html_mod.unescape(og_desc.group(1)))
        if m:
            item["author"] = m.group(1).strip()
    lic_section = re.search(r'eg-asset-license"[^>]*>.*?<h2>(.*?)</h2>\s*<p>(.*?)</p>', page, re.S)
    if lic_section:
        item["license"] = clean_text(lic_section.group(1))
        item["license_text"] = clean_text(lic_section.group(2))
    lic = None if lic_section else re.search(r"(Basic License|Premium License|Marketplace[^\n<]*)\s*</[^>]+>\s*([^<]{10,400})", page, re.S)
    if lic:
        item["license"] = clean_text(lic.group(1))
        item["license_text"] = clean_text(lic.group(2))
    elif not lic_section and "Basic License" in page:
        item["license"] = "Basic License"
        i = page.find("Basic License")
        item["license_text"] = clean_text(page[i:i + 400]).replace("Basic License", "", 1).strip()
    if item.get("license_text"):
        item["license_text"] = re.split(r"\s*(Uploaded by the community|Report content)\b", item["license_text"])[0].strip()
    cmd = BOT_CMD.search(page)
    if cmd:
        item["bot_command"] = cmd.group(1)
    if anchor:
        item["internal_id"] = int(anchor.group("internal"))
    desc = re.search(r'<h1[^>]*>.*?</h1>\s*<p[^>]*>(.*?)</p>', page, re.S)
    if desc:
        item["description"] = clean_text(desc.group(1))
    item["source"] = "detail"
    return enrich_names(item)


def parse_pack_detail(page: str, slug_hint: str = "") -> dict:
    item = parse_detail(page, "pack", slug_hint)
    members: list[dict] = []
    seen: set[str] = set()
    for m in re.finditer(r'href="(?:https://emoji\.gg)?/emoji/(?P<slug>[0-9]+[^"/]*)">\s*<img src="(?P<src>https://cdn3\.emoji\.gg/emojis/[^"]+)"', page):
        slug = m.group("slug")
        if slug in seen:
            continue
        seen.add(slug)
        member = item_base("emoji", slug, m.group("src"))
        member["source"] = "pack"
        members.append(enrich_names(member))
    item["members"] = members
    item["amount"] = item.get("amount") or len(members)
    item["format"] = "zip"
    item["image_url"] = members[0]["image_url"] if members else item["image_url"]
    item["preview_images"] = [m["image_url"] for m in members[:6]]
    return enrich_names(item)


# --------------------------------------------------------------------------- fetching
def listing_url(type_: str, tag: str, page: int = 1, sort: str = "recent") -> str:
    plural = {"emoji": "emojis", "sticker": "stickers", "pack": "packs"}[type_]
    url = f"{BASE}/{plural}/{urllib.parse.quote(tag, safe='-')}"
    params = []
    if page > 1:
        params.append(f"page={page}")
    if sort != "recent":
        params.append(f"sort={sort}")
    if params:
        url += "&" + "&".join(params)  # site's canonical form; ?page= also works
    return url


def search_url(type_: str, query: str, page: int = 1) -> str:
    path = {"emoji": "/search", "sticker": "/search/stickers", "pack": "/search/packs"}[type_]
    url = f"{BASE}{path}?q={urllib.parse.quote_plus(query)}"
    if page > 1:
        url += f"&page={page}"
    return url


def collect(client: Client, make_url, parser, limit: int, animated_only: bool = False) -> list[dict]:
    items: list[dict] = []
    seen: set[str] = set()
    page_no = 1
    while len(items) < limit and page_no <= 20:
        page_html = client.get_text(make_url(page_no))
        batch = parser(page_html)
        new = [b for b in batch if b["slug"] not in seen]
        if not new:
            break
        for b in new:
            seen.add(b["slug"])
            if animated_only and not b["animated"]:
                continue
            items.append(b)
            if len(items) >= limit:
                break
        page_no += 1
    return items[:limit]


def fetch_detail(client: Client, target: str, type_: str | None = None) -> dict:
    url, type_, slug = resolve_target(target, type_)
    page = client.get_text(url, ttl=7 * 24 * 3600)
    if type_ == "pack":
        return parse_pack_detail(page, slug)
    return parse_detail(page, type_, slug)


def resolve_target(target: str, type_: str | None = None) -> tuple[str, str, str]:
    target = target.strip()
    m = re.search(r"emoji\.gg/(emoji|sticker|pack)/([0-9]+[^/?#\s]+)", target)
    if m:
        return f"{BASE}/{m.group(1)}/{m.group(2)}", m.group(1), m.group(2)
    m = re.search(r"cdn3\.emoji\.gg/(emojis|stickers)/([^/?#\s]+)", target)
    if m:
        slug = m.group(2).rsplit(".", 1)[0]
        singular = "emoji" if m.group(1) == "emojis" else "sticker"
        return f"{BASE}/{singular}/{slug}", singular, slug
    if re.match(r"^[0-9]+[-_].+", target):
        slug = target.rsplit(".", 1)[0] if "." in target else target
        type_ = type_ or "emoji"
        return f"{BASE}/{type_}/{slug}", type_, slug
    raise SkillError(f"Could not parse target {target!r}. Pass a detail URL, a CDN URL, or an id-slug like 19599-kittenpray.")


def api_categories(client: Client) -> dict:
    data = client.get_json(f"{BASE}/api?request=categories")
    return data if isinstance(data, dict) else {}


def api_emojis(client: Client) -> list[dict]:
    data = client.get_json(f"{BASE}/api")
    out = []
    cats = {}
    try:
        cats = api_categories(client)
    except SkillError:
        pass
    for row in data if isinstance(data, list) else []:
        item = item_base("emoji", row.get("slug", ""), row.get("image", ""))
        item["name"] = row.get("title") or item["name"]
        item["author"] = row.get("submitted_by") or None
        item["category"] = cats.get(str(row.get("category")), str(row.get("category")))
        item["license"] = str(row.get("license")) if row.get("license") is not None else None
        item["faves"] = row.get("faves")
        item["source"] = "api"
        out.append(enrich_names(item))
    return out


def api_packs(client: Client) -> list[dict]:
    data = client.get_json(f"{BASE}/api/packs")
    out = []
    for row in data if isinstance(data, list) else []:
        files = [f.strip() for f in (row.get("emojis") or "").split(",") if f.strip()]
        previews = [f"https://cdn3.emoji.gg/emojis/{f}" for f in files[:6]]
        item = item_base("pack", row.get("slug", ""), previews[0] if previews else "")
        item["name"] = (row.get("name") or item["name"]).strip()
        item["description"] = clean_text(row.get("description") or "")
        item["tags"] = [t for t in (row.get("category") or "").split(",") if t]
        item["amount"] = row.get("amount") or len(files)
        item["format"] = "zip"
        item["preview_images"] = previews
        item["members"] = [
            enrich_names(item_base("emoji", f.rsplit(".", 1)[0], f"https://cdn3.emoji.gg/emojis/{f}"))
            for f in files
        ]
        item["source"] = "api"
        out.append(enrich_names(item))
    return out


# --------------------------------------------------------------------------- download
MAGIC = [
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"GIF87a", "gif"),
    (b"GIF89a", "gif"),
    (b"\xff\xd8\xff", "jpg"),
]


def sniff_format(data: bytes) -> str | None:
    for magic, fmt in MAGIC:
        if data.startswith(magic):
            return fmt
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def safe_filename(item: dict, fmt: str) -> str:
    base = slugify(item.get("name") or item["slug"])
    return f"{item['slug']}-{base}.{fmt}" if not item["slug"].endswith(base) else f"{item['slug']}.{fmt}"


def download_item(client: Client, item: dict, out_dir: Path, preset: str, size: int | None, max_bytes: int) -> dict:
    url = item["image_url"]
    host = urllib.parse.urlparse(url).hostname or ""
    if host not in CDN_HOSTS:
        raise SkillError(f"Refusing non-emoji.gg host: {url}")
    data = client.get(url, ttl=30 * 24 * 3600)
    if len(data) > max_bytes:
        raise SkillError(f"{item['slug']} is {len(data)} bytes, over the {max_bytes} byte cap (raise --max-mb if intended).")
    fmt = sniff_format(data)
    if not fmt:
        raise SkillError(f"{item['slug']} did not return a PNG/GIF/JPG/WEBP image (got {len(data)} bytes).")
    item = dict(item)
    item["format"] = fmt
    item["animated"] = fmt == "gif" or item.get("animated", False)
    item["sha256"] = hashlib.sha256(data).hexdigest()
    item["bytes"] = len(data)
    warnings: list[str] = []

    square, preset_max, out_fmt, _label = PRESETS[preset]
    if size:
        square = size
    final_fmt = out_fmt or fmt
    if square or out_fmt:
        resized, warn = resize_image(data, fmt, square, final_fmt)
        if resized is not None:
            data = resized
            fmt = final_fmt
            item["resized_to"] = square
        else:
            warnings.append(warn)
            fmt = fmt
    if preset_max and len(data) > preset_max:
        warnings.append(f"File is {len(data) // 1024} KB, over the {preset} limit of {preset_max // 1024} KB.")
    dims = image_dimensions(data)
    if dims:
        item["width"], item["height"], item["has_alpha"] = dims
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / safe_filename(item, fmt)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)
    item["local_path"] = str(path)
    item["bytes"] = len(data)
    if warnings:
        item["warnings"] = warnings
    return item


def image_dimensions(data: bytes):
    try:
        from PIL import Image
    except ImportError:
        return None
    try:
        with Image.open(io.BytesIO(data)) as im:
            has_alpha = im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)
            return im.width, im.height, bool(has_alpha)
    except Exception:
        return None


def resize_image(data: bytes, fmt: str, square: int | None, out_fmt: str):
    try:
        from PIL import Image, ImageSequence
    except ImportError:
        return None, "Pillow is not installed, so the original file was kept. Install with: pip install Pillow"
    try:
        im = Image.open(io.BytesIO(data))
        if fmt == "gif" and getattr(im, "is_animated", False) and out_fmt == "gif":
            frames, durations = [], []
            for frame in ImageSequence.Iterator(im):
                frames.append(_fit_square(frame.convert("RGBA"), square))
                durations.append(frame.info.get("duration", 100))
            buf = io.BytesIO()
            frames[0].save(buf, format="GIF", save_all=True, append_images=frames[1:],
                           duration=durations, loop=im.info.get("loop", 0), disposal=2)
            return buf.getvalue(), ""
        rgba = _fit_square(im.convert("RGBA"), square) if square else im.convert("RGBA")
        buf = io.BytesIO()
        if out_fmt == "webp":
            rgba.save(buf, format="WEBP", quality=90, method=4)
        elif out_fmt == "jpg":
            bg = Image.new("RGB", rgba.size, (255, 255, 255))
            bg.paste(rgba, mask=rgba.split()[-1])
            bg.save(buf, format="JPEG", quality=92)
        else:
            rgba.save(buf, format="PNG", optimize=True)
        warn = ""
        if fmt == "gif" and out_fmt != "gif":
            warn = "Animated GIF was flattened to its first frame for this preset."
        return buf.getvalue(), warn
    except Exception as e:
        return None, f"Resize failed ({e}); original file was kept."


def _fit_square(im, square: int):
    from PIL import Image
    im.thumbnail((square, square), Image.LANCZOS)
    canvas = Image.new("RGBA", (square, square), (0, 0, 0, 0))
    canvas.paste(im, ((square - im.width) // 2, (square - im.height) // 2), im)
    return canvas


# --------------------------------------------------------------------------- outputs
def write_manifest(items: list[dict], out_dir: Path, query: str = "") -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "source": "https://emoji.gg",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "query": query,
        "count": len(items),
        "items": items,
        "notes": [
            "Keep this manifest and credits.md with the assets.",
            "Basic License items may be used where access to the emoji is not charged; check each detail page before paid, commercial, streaming, or marketplace use.",
            "Do not use the emoji.gg API data to build a competing emoji directory (developer API agreement).",
        ],
    }
    mp = out_dir / "manifest.json"
    mp.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = ["# Credits — emoji.gg assets", "", f"Generated {manifest['generated_at']} from https://emoji.gg", ""]
    for it in items:
        lines.append(f"- **{it.get('name')}** (`{it['slug']}`) by {it.get('author') or 'unknown creator'} — {it['page_url']} — license: {it.get('license') or 'see detail page'}")
    lines += ["", "Remove any asset promptly if its creator or emoji.gg asks (DMCA: https://emoji.gg/content)."]
    cp = out_dir / "credits.md"
    cp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return mp, cp


def contact_sheet(items: list[dict], out_path: Path, title: str = "emoji.gg candidates") -> Path:
    import base64

    mime = {"png": "image/png", "gif": "image/gif", "webp": "image/webp", "jpg": "image/jpeg", "jpeg": "image/jpeg"}
    cards = []
    for it in items:
        src = it["image_url"]
        lp = it.get("local_path")
        if lp and Path(lp).exists():
            blob = Path(lp).read_bytes()
            if len(blob) <= 1_500_000:
                # Embed so the sheet renders as one portable file (agent previews often lack a file base URL).
                src = f"data:{mime.get(it['format'], 'image/png')};base64," + base64.b64encode(blob).decode()
            else:
                src = os.path.relpath(lp, out_path.parent)
        meta = " · ".join(x for x in [f".{it['format']}", "animated" if it["animated"] else "static",
                                      f"{it['downloads']} downloads" if it.get("downloads") is not None else ""] if x)
        cards.append(
            f'<figure><div class="art"><img src="{html_mod.escape(str(src))}" alt="{html_mod.escape(it.get("name") or "")}"></div>'
            f'<figcaption><strong>{html_mod.escape(it.get("name") or it["slug"])}</strong><br><code>{it["slug"]}</code><br>{meta}<br>'
            f'<a href="{it["page_url"]}">detail page</a></figcaption></figure>'
        )
    doc = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{html_mod.escape(title)}</title>
<style>body{{font-family:system-ui,sans-serif;margin:24px;background:#171717;color:#f5f5f5}}h1{{font-size:20px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:14px}}
figure{{margin:0;background:#242424;border-radius:12px;padding:10px;text-align:center}}
.art{{height:110px;display:grid;place-items:center;border-radius:8px;background:repeating-conic-gradient(#3a3a3a 0 25%,#2c2c2c 0 50%) 0 0/18px 18px}}
img{{max-width:100px;max-height:100px}}figcaption{{font-size:12px;margin-top:8px;line-height:1.5;overflow-wrap:anywhere}}a{{color:#8ab4ff}}code{{color:#ffd479;word-break:break-all}}</style></head>
<body><h1>{html_mod.escape(title)}</h1><p>{len(items)} assets from emoji.gg. Checkerboard shows transparency. Refer to each by name or slug.</p>
<div class="grid">{''.join(cards)}</div></body></html>"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(doc, encoding="utf-8")
    return out_path


def print_items(items: list[dict], fmt: str, extra: dict | None = None):
    if fmt == "json":
        payload = {"count": len(items), "items": items}
        if extra:
            payload.update(extra)
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return
    if not items:
        print("No results. Try a broader tag (cat, pepe, meme, anime, cute, animated) or a shorter search.")
        return
    for it in items:
        dl = f" · {it['downloads']} downloads" if it.get("downloads") is not None else ""
        anim = " · animated" if it["animated"] else ""
        print(f"- {it.get('name')} (`{it['slug']}`) · .{it['format']}{anim}{dl}")
        print(f"  image: {it['image_url']}")
        print(f"  page:  {it['page_url']}")
        if it.get("local_path"):
            print(f"  file:  {it['local_path']}")
        for w in it.get("warnings", []):
            print(f"  warning: {w}")
    if extra:
        for k, v in extra.items():
            print(f"{k}: {v}")


# --------------------------------------------------------------------------- commands
def cmd_search(client: Client, args) -> int:
    types = ["emoji", "sticker"] if args.type == "all" else [args.type]
    items: list[dict] = []
    for t in types:
        if t == "pack":
            items += search_packs(client, args.query, args.limit)
        else:
            items += collect(
                client,
                lambda p, t=t: search_url(t, args.query, p),
                lambda page, t=t: parse_listing(page, t),
                args.limit,
                animated_only=args.animated,
            )
    items = items[: args.limit] if args.type != "all" else items
    extra = {}
    if args.contact_sheet:
        p = contact_sheet(items, Path(args.contact_sheet), f"emoji.gg search: {args.query}")
        extra["contact_sheet"] = str(p)
    print_items(items, args.format, extra)
    return 0


def search_packs(client: Client, query: str, limit: int) -> list[dict]:
    found: dict[str, dict] = {}
    try:
        q = query.lower()
        for p in api_packs(client):
            hay = f"{p['name']} {p.get('description','')} {' '.join(p.get('tags', []))}".lower()
            if all(word in hay for word in q.split()):
                found[p["slug"]] = p
    except SkillError:
        pass
    tag_items = collect(client, lambda p: search_url("pack", query, p), parse_pack_listing, limit)
    for it in tag_items:
        found.setdefault(it["slug"], it)
    return list(found.values())[:limit]


def cmd_tag(client: Client, args) -> int:
    parser = parse_pack_listing if args.type == "pack" else (lambda page: parse_listing(page, args.type))
    items = collect(client, lambda p: listing_url(args.type, args.tag, p, args.sort), parser, args.limit, animated_only=args.animated)
    extra = {}
    if args.contact_sheet:
        extra["contact_sheet"] = str(contact_sheet(items, Path(args.contact_sheet), f"emoji.gg {args.type} tag: {args.tag}"))
    print_items(items, args.format, extra)
    return 0


def cmd_detail(client: Client, args) -> int:
    item = fetch_detail(client, args.target, args.type)
    if args.format == "json":
        print(json.dumps(item, indent=2, ensure_ascii=False))
    else:
        print_items([item], "md")
        for key in ("author", "category", "dimensions", "file_size", "license", "license_text", "description"):
            if item.get(key):
                print(f"{key}: {item[key]}")
        if item.get("tags"):
            print("tags: " + ", ".join(item["tags"]))
        print(f"bot: {item.get('bot_command')}")
        print(f"markdown: {item['markdown']}")
        if item.get("members"):
            print(f"members: {len(item['members'])} (use `pack` command to download them)")
    return 0


def gather_for_download(client: Client, args) -> tuple[list[dict], str]:
    if args.from_manifest:
        data = json.loads(Path(args.from_manifest).read_text(encoding="utf-8"))
        return data.get("items", []), data.get("query", "")
    if args.targets:
        items = []
        for t in args.targets:
            if t.startswith("http") or re.match(r"^[0-9]+[-_]", t):
                items.append(fetch_detail(client, t, None if args.type == "all" else args.type))
            else:
                raise SkillError(f"Target {t!r} is not a URL or id-slug. Use --query for text search.")
        return items, " ".join(args.targets)
    if not args.query:
        raise SkillError("Give --query, one or more targets (URL / id-slug), or --from-manifest.")
    types = ["emoji", "sticker"] if args.type == "all" else [args.type]
    items = []
    for t in types:
        if t == "pack":
            raise SkillError("Use the `pack` command for packs, or `search --type pack` to browse them.")
        items += collect(client, lambda p, t=t: search_url(t, args.query, p),
                         lambda page, t=t: parse_listing(page, t), args.limit, animated_only=args.animated)
    return items, args.query


def cmd_download(client: Client, args) -> int:
    if args.limit > args.max_downloads:
        raise SkillError(f"--limit {args.limit} exceeds --max-downloads {args.max_downloads}. Raise --max-downloads only with the user's clear go-ahead for a bulk download.")
    items, query = gather_for_download(client, args)
    if args.details:
        enriched = []
        for it in items:
            try:
                enriched.append(fetch_detail(client, it["page_url"]))
            except SkillError:
                enriched.append(it)
        items = enriched
    out_dir = Path(args.out)
    downloaded, failures = [], []
    seen_hash: set[str] = set()
    for it in items[: args.limit]:
        try:
            got = download_item(client, it, out_dir, args.preset, args.size, int(args.max_mb * 1024 * 1024))
            if got["sha256"] in seen_hash:
                failures.append({"slug": it["slug"], "error": "duplicate file content, skipped"})
                Path(got["local_path"]).unlink(missing_ok=True)
                continue
            seen_hash.add(got["sha256"])
            downloaded.append(got)
        except SkillError as e:
            failures.append({"slug": it["slug"], "error": str(e)})
    mp, cp = write_manifest(downloaded, out_dir, query)
    extra = {"manifest": str(mp), "credits": str(cp), "failures": failures}
    if args.contact_sheet:
        extra["contact_sheet"] = str(contact_sheet(downloaded, out_dir / "contact-sheet.html", f"Downloaded: {query}"))
    if args.zip and downloaded:
        zp = out_dir / (slugify(query or "emoji-gg") + ".zip")
        with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
            for it in downloaded:
                z.write(it["local_path"], Path(it["local_path"]).name)
            z.write(mp, "manifest.json")
            z.write(cp, "credits.md")
        extra["zip"] = str(zp)
    print_items(downloaded, args.format, extra)
    return 0 if downloaded else 1


def cmd_pack(client: Client, args) -> int:
    pack = fetch_detail(client, args.target, "pack")
    members = pack.get("members") or []
    if not members:
        # API packs carry the member filenames even when the detail grid changes.
        for p in api_packs(client):
            if p["slug"] == pack["slug"]:
                members = p.get("members") or []
                break
    if not members:
        raise SkillError("No pack members found on the detail page or API. Open the pack page in a browser to check it still exists.")
    out_dir = Path(args.out) if args.out else Path("emoji-gg-downloads") / pack["slug"]
    downloaded, failures = [], []
    if len(members) > args.max_downloads:
        failures.append({"slug": pack["slug"], "error": f"pack has {len(members)} members; downloaded the first {args.max_downloads} (per-run cap). Raise --max-downloads only with the user's clear go-ahead."})
    for m in members[: args.max_downloads]:
        try:
            downloaded.append(download_item(client, m, out_dir, args.preset, args.size, int(args.max_mb * 1024 * 1024)))
        except SkillError as e:
            failures.append({"slug": m["slug"], "error": str(e)})
    mp, cp = write_manifest(downloaded, out_dir, f"pack {pack['slug']}")
    extra = {"pack": pack["name"], "pack_page": pack["page_url"], "manifest": str(mp), "credits": str(cp), "failures": failures,
             "note": "Members were downloaded individually from their public CDN images. The official pack ZIP on emoji.gg is login-gated and was not bypassed."}
    if args.zip and downloaded:
        zp = out_dir / (pack["slug"] + ".zip")
        with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
            for it in downloaded:
                z.write(it["local_path"], Path(it["local_path"]).name)
            z.write(mp, "manifest.json")
            z.write(cp, "credits.md")
        extra["zip"] = str(zp)
    if args.contact_sheet:
        extra["contact_sheet"] = str(contact_sheet(downloaded, out_dir / "contact-sheet.html", f"Pack: {pack['name']}"))
    print_items(downloaded, args.format, extra)
    return 0 if downloaded else 1


def cmd_packs(client: Client, args) -> int:
    items = search_packs(client, args.query, args.limit) if args.query else api_packs(client)[: args.limit]
    print_items(items, args.format)
    return 0


def cmd_categories(client: Client, args) -> int:
    cats = api_categories(client)
    if args.format == "json":
        print(json.dumps(cats, indent=2, ensure_ascii=False))
    else:
        for k, v in cats.items():
            print(f"{k}: {v}")
    return 0


def cmd_api_search(client: Client, args) -> int:
    q = args.query.lower()
    items = [it for it in api_emojis(client) if q in it["name"].lower() or q in it["slug"].lower()]
    print_items(items[: args.limit], args.format, {"note": "Legacy API subset (~5,450 emojis). HTML `search` covers the full current catalog."})
    return 0


def cmd_contact_sheet(client: Client, args) -> int:
    data = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    items = data.get("items", [])
    out = Path(args.out)
    # Local paths in the manifest may be relative to the manifest folder.
    for it in items:
        lp = it.get("local_path")
        if lp and not Path(lp).is_absolute():
            cand = Path(args.manifest).parent / Path(lp).name
            if cand.exists():
                it["local_path"] = str(cand)
    p = contact_sheet(items, out, args.title)
    print(str(p))
    return 0


def cmd_verify(client: Client, args) -> int:
    data = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    ok, bad = 0, []
    for it in data.get("items", []):
        lp = it.get("local_path")
        path = Path(lp) if lp else None
        if path and not path.is_absolute():
            path = Path(args.manifest).parent / path.name
        if not path or not path.exists():
            bad.append({"slug": it["slug"], "error": "missing file"})
            continue
        blob = path.read_bytes()
        if not sniff_format(blob):
            bad.append({"slug": it["slug"], "error": "not a valid PNG/GIF/JPG/WEBP"})
            continue
        if it.get("sha256") and hashlib.sha256(blob).hexdigest() != it["sha256"] and not it.get("resized_to"):
            bad.append({"slug": it["slug"], "error": "sha256 mismatch (file changed since download)"})
            continue
        ok += 1
    print(json.dumps({"ok": ok, "bad": bad}, indent=2))
    return 0 if not bad else 1


# --------------------------------------------------------------------------- main
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="emoji_gg.py", description="Search, preview, and download stickers/emojis/packs from emoji.gg (stdlib only).")
    p.add_argument("--version", action="version", version=VERSION)
    p.add_argument("--cache-dir", default=None, help="Cache folder (default: ~/.cache/emoji-gg-skill or $EMOJI_GG_CACHE)")
    p.add_argument("--no-cache", action="store_true")
    p.add_argument("--delay", type=float, default=0.8, help="Seconds between requests (default 0.8; keep polite)")
    p.add_argument("--timeout", type=int, default=25)
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp, fmt=True):
        sp.add_argument("--format", choices=("json", "md"), default="json")
        sp.add_argument("--limit", type=int, default=24)
        return sp

    sp = common(sub.add_parser("search", help="Search emojis/stickers/packs by text"))
    sp.add_argument("query")
    sp.add_argument("--type", choices=("emoji", "sticker", "pack", "all"), default="emoji")
    sp.add_argument("--animated", action="store_true", help="Only animated (GIF) results")
    sp.add_argument("--contact-sheet", metavar="FILE.html", help="Also write an HTML preview grid")
    sp.set_defaults(fn=cmd_search)

    sp = common(sub.add_parser("tag", help="Browse a tag/category listing, e.g. cat, pepe, animated"))
    sp.add_argument("tag")
    sp.add_argument("--type", choices=("emoji", "sticker", "pack"), default="emoji")
    sp.add_argument("--sort", choices=SORTS, default="recent")
    sp.add_argument("--animated", action="store_true")
    sp.add_argument("--contact-sheet", metavar="FILE.html")
    sp.set_defaults(fn=cmd_tag)

    sp = sub.add_parser("detail", help="Full metadata for one emoji/sticker/pack (URL or id-slug)")
    sp.add_argument("target")
    sp.add_argument("--type", choices=("emoji", "sticker", "pack"), default=None)
    sp.add_argument("--format", choices=("json", "md"), default="json")
    sp.set_defaults(fn=cmd_detail)

    sp = sub.add_parser("download", help="Download by --query, targets, or --from-manifest; writes manifest.json + credits.md")
    sp.add_argument("targets", nargs="*", help="Detail/CDN URLs or id-slugs")
    sp.add_argument("--query")
    sp.add_argument("--from-manifest")
    sp.add_argument("--type", choices=("emoji", "sticker", "all"), default="emoji")
    sp.add_argument("--limit", type=int, default=12)
    sp.add_argument("--max-downloads", type=int, default=50, help="Hard cap per run (default 50)")
    sp.add_argument("--animated", action="store_true")
    sp.add_argument("--out", default="emoji-gg-downloads")
    sp.add_argument("--preset", choices=tuple(PRESETS), default="original")
    sp.add_argument("--size", type=int, default=None, help="Square size override (needs Pillow)")
    sp.add_argument("--max-mb", type=float, default=15)
    sp.add_argument("--details", action="store_true", help="Fetch each detail page for author/license metadata (slower)")
    sp.add_argument("--zip", action="store_true")
    sp.add_argument("--contact-sheet", action="store_true")
    sp.add_argument("--format", choices=("json", "md"), default="json")
    sp.set_defaults(fn=cmd_download)

    sp = sub.add_parser("pack", help="Download every member of a pack (URL or id-slug)")
    sp.add_argument("target")
    sp.add_argument("--out", default=None)
    sp.add_argument("--preset", choices=tuple(PRESETS), default="original")
    sp.add_argument("--size", type=int, default=None)
    sp.add_argument("--max-mb", type=float, default=15)
    sp.add_argument("--max-downloads", type=int, default=50, help="Hard cap per run (default 50, same as download)")
    sp.add_argument("--zip", action="store_true")
    sp.add_argument("--contact-sheet", action="store_true")
    sp.add_argument("--format", choices=("json", "md"), default="json")
    sp.set_defaults(fn=cmd_pack)

    sp = common(sub.add_parser("packs", help="List/search packs (API latest + site search)"))
    sp.add_argument("query", nargs="?", default="")
    sp.set_defaults(fn=cmd_packs)

    sp = sub.add_parser("categories", help="API emoji categories")
    sp.add_argument("--format", choices=("json", "md"), default="md")
    sp.set_defaults(fn=cmd_categories)

    sp = common(sub.add_parser("api-search", help="Search the legacy API emoji subset by title (cached)"))
    sp.add_argument("query")
    sp.set_defaults(fn=cmd_api_search)

    sp = sub.add_parser("contact-sheet", help="Build an HTML preview grid from a manifest.json")
    sp.add_argument("--manifest", required=True)
    sp.add_argument("--out", default="contact-sheet.html")
    sp.add_argument("--title", default="emoji.gg candidates")
    sp.set_defaults(fn=cmd_contact_sheet)

    sp = sub.add_parser("verify", help="Verify downloaded files against a manifest.json")
    sp.add_argument("--manifest", required=True)
    sp.set_defaults(fn=cmd_verify)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    client = Client(Path(args.cache_dir) if args.cache_dir else default_cache_dir(),
                    delay=args.delay, timeout=args.timeout, use_cache=not args.no_cache)
    try:
        return args.fn(client, args)
    except SkillError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
