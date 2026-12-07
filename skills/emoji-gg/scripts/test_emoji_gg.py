#!/usr/bin/env python3
"""Offline tests for emoji_gg.py parsers/helpers. Run: python3 scripts/test_emoji_gg.py

Fixtures are minimal synthetic HTML matching the card/detail structure
observed on emoji.gg on 2026-12-07 (not copied page content).
Live smoke tests are separate and manual; see README.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import emoji_gg as eg  # noqa: E402

LISTING = """
<div class="card asset-card eg-card">
<a class="eg-card-hitarea" href="https://emoji.gg/emoji/436154-cat-gun" aria-label="View Cat_gun"></a>
<div class="card-image asset eg-card-media tw-relative">
<span class="eg-badge eg-badge-neutral item-badge item-badge-left">.gif</span>
<span class="eg-badge eg-badge-neutral item-badge item-badge-right"><i class="fas fa-download"></i> 375</span>
<img src="https://emoji.gg/assets/design/loading.svg" data-src="https://cdn3.emoji.gg/emojis/436154-cat-gun.gif" alt="Cat_gun Emoji" class="lazy">
<a href="https://emoji.gg/emoji/436154-cat-gun" class="btn">View</a></div></div>
<div class="card asset-card eg-card">
<a class="eg-card-hitarea" href="https://emoji.gg/emoji/174375-isforme" aria-label="View isforme"></a>
<span class="item-badge-left">.png</span>
<span class="item-badge-right"><i class="fas fa-download"></i> 27.2K</span>
<img data-src="https://cdn3.emoji.gg/emojis/174375-isforme.png" alt="isforme Emoji">
</div>
"""

STICKER_LISTING = """
<a href="https://emoji.gg/sticker/416413-cat"></a>
<span class="item-badge-left">.gif</span>
<span class="item-badge-right"><i class="fas fa-download"></i> 42</span>
<img data-src="https://cdn3.emoji.gg/stickers/416413-cat.gif" alt="cat Sticker">
"""

PACK_LISTING = """
<div class="card asset-card eg-card eg-card-pack">
<a class="eg-card-hitarea" href="https://emoji.gg/pack/216688-cats" aria-label="View cats"></a>
<div class="eg-pack-mosaic eg-card-mosaic">
<img src="https://cdn3.emoji.gg/emojis/5498_catJAM.gif" alt="">
<img src="https://cdn3.emoji.gg/emojis/1499-vibecat.gif" alt="">
</div>
<span class="item-badge-right"><i class="fas fa-download"></i> 10.7K</span>
<a href="https://emoji.gg/pack/216688-cats" class="tw-font-semibold eg-card-title">cats</a>
<span class="eg-card-creator">— : someuser</span>
</div>
"""

DETAIL = """
<meta property="og:image" content="https://cdn3.emoji.gg/emojis/19599-kittenpray.png">
<meta property="og:description" content="KittenPray emoji by zerotonin. kitten praying - Discord emoji">
<a href="#" class="btn item-click download" data-id="207417" data-type="emoji" data-image="https://cdn3.emoji.gg/emojis/19599-kittenpray.png" data-name="19599-kittenpray">Download Emoji</a>
<h1 class="eg-h3"> KittenPray Discord Emoji </h1>
<p class="tw-mb-3"> kitten praying </p>
<a href="https://emoji.gg/emojis/pray" class="eg-badge eg-bg-primary tw-no-underline"> Pray </a>
<a href="https://emoji.gg/emojis/cat" class="eg-badge eg-bg-primary tw-no-underline"> Cat </a>
<input id="discord-bot-slash" value='/add type:emoji id:png:19599-kittenpray'>
<li><span class="eg-meta-label">Downloads</span><span class="eg-meta-value">2633</span></li>
<li><span class="eg-meta-label">Filetype</span><span class="eg-meta-value">image/png</span></li>
<li><span class="eg-meta-label">Dimensions</span><span class="eg-meta-value">355x465</span></li>
<li><span class="eg-meta-label">Emoji ID</span><span class="eg-meta-value">19599-kittenpray</span></li>
<a href="https://emoji.gg/user/197288071480213504">zerotonin</a>
<div>Basic License <span>This license grants you permission to use this emoji on Discord, Slack and any other platform where the user is not charged for access to the emoji.</span></div>
"""

PACK_DETAIL = """
<h1 class="eg-h3">cats Emoji Pack</h1>
<p class="tw-mb-3">bop bop cat catcat</p>
<li><span class="eg-meta-label">Downloads</span><span class="eg-meta-value">10704</span></li>
<li><span class="eg-meta-label">Emojis</span><span class="eg-meta-value">30</span></li>
<li><span class="eg-meta-label">Pack ID</span><span class="eg-meta-value">216688-cats</span></li>
<a href="https://emoji.gg/emoji/1499-vibecat"><img src="https://cdn3.emoji.gg/emojis/1499-vibecat.gif" alt="Emoji"></a>
<a href="https://emoji.gg/emoji/3301-kitty-blush"><img src="https://cdn3.emoji.gg/emojis/3301-kitty-blush.png" alt="Emoji"></a>
"""


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        raise SystemExit(1)


items = eg.parse_listing(LISTING, "emoji")
check("listing count", len(items) == 2)
check("listing slug/name", items[0]["slug"] == "436154-cat-gun" and items[0]["name"] == "Cat_gun")
check("listing animated", items[0]["animated"] is True and items[0]["format"] == "gif")
check("listing downloads", items[0]["downloads"] == 375)
check("listing K count", items[1]["downloads"] == 27200)
check("listing page url", items[0]["page_url"] == "https://emoji.gg/emoji/436154-cat-gun")
check("bot command", items[0]["bot_command"] == "/add type:emoji id:gif:436154-cat-gun")

sitems = eg.parse_listing(STICKER_LISTING, "sticker")
check("sticker listing", len(sitems) == 1 and sitems[0]["type"] == "sticker" and sitems[0]["animated"])

packs = eg.parse_pack_listing(PACK_LISTING)
check("pack listing", len(packs) == 1 and packs[0]["slug"] == "216688-cats" and packs[0]["downloads"] == 10700)
check("pack previews", len(packs[0]["preview_images"]) == 2)

d = eg.parse_detail(DETAIL, "emoji")
check("detail name", d["name"] == "KittenPray")
check("detail author", d["author"] == "zerotonin")
check("detail tags", d["tags"] == ["pray", "cat"])
check("detail meta", d["downloads"] == 2633 and d["dimensions"] == "355x465" and d["format"] == "png")
check("detail license", d["license"] == "Basic License" and "not charged" in (d["license_text"] or ""))
check("detail bot", d["bot_command"] == "/add type:emoji id:png:19599-kittenpray")

d2 = eg.parse_detail(DETAIL.replace(
    "<div>Basic License <span>This license grants you permission to use this emoji on Discord, Slack and any other platform where the user is not charged for access to the emoji.</span></div>",
    '<section class="eg-panel eg-asset-license"><div><h2>Basic with credits License</h2><p>Use where access is not charged. You must credit the original author.</p></div></section>'), "emoji")
check("detail credits license", d2["license"] == "Basic with credits License" and "credit" in (d2["license_text"] or ""))

pd = eg.parse_pack_detail(PACK_DETAIL, "216688-cats")
check("pack detail members", len(pd["members"]) == 2 and pd["amount"] == 30)

check("parse_count", eg.parse_count("1.5M") == 1500000 and eg.parse_count("42") == 42 and eg.parse_count("") is None)
check("platform_name", eg.platform_name("Kitten Pray!!") == "kitten_pray" and len(eg.platform_name("x" * 50)) <= 32)
check("listing_url page", eg.listing_url("emoji", "cat", 2, "downloads") == "https://emoji.gg/emojis/cat&page=2&sort=downloads")
check("search_url", eg.search_url("sticker", "cat dance", 2) == "https://emoji.gg/search/stickers?q=cat+dance&page=2")
check("resolve cdn", eg.resolve_target("https://cdn3.emoji.gg/stickers/61300-seals-kiss.gif")[1] == "sticker")
check("sniff png", eg.sniff_format(b"\x89PNG\r\n\x1a\nrest") == "png")
check("sniff webp", eg.sniff_format(b"RIFFxxxxWEBPrest") == "webp")
check("sniff reject html", eg.sniff_format(b"<html>nope</html>") is None)

try:
    from PIL import Image
    import io
    buf = io.BytesIO()
    Image.new("RGBA", (10, 20), (255, 0, 0, 128)).save(buf, format="PNG")
    out, warn = eg.resize_image(buf.getvalue(), "png", 32, "png")
    dims = eg.image_dimensions(out) if out else None
    check("resize square", dims is not None and dims[0] == 32 and dims[1] == 32)
except ImportError:
    print("SKIP resize (Pillow not installed)")

import tempfile

with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    img = td / "x.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\nfake")
    item = eg.enrich_names(eg.item_base("emoji", "1-x", "https://cdn3.emoji.gg/emojis/1-x.png"))
    item["local_path"] = str(img)
    sheet = eg.contact_sheet([item], td / "sheet.html", "test")
    check("contact sheet embeds data uri", "data:image/png;base64," in sheet.read_text())

parser = eg.build_parser()
check("download cap default 50", parser.parse_args(["download", "--query", "x"]).max_downloads == 50)
check("pack cap default 50", parser.parse_args(["pack", "1-x"]).max_downloads == 50)

print("All offline tests passed.")
