# emoji.gg endpoints and parsing notes

Verified live on 2026-12-07. The CLI in `scripts/emoji_gg.py` implements everything below; this file exists so an agent can recover when the site changes.

## Official developer API (legacy v1)

Base: `https://emoji.gg/api` (docs: https://emoji.gg/developer). API v2 was announced as not ready.

| Endpoint | Returns | Notes |
| --- | --- | --- |
| `GET /api` | JSON array of ~5,450 emojis | Legacy subset only, not the full catalog. Fields: `id`, `title`, `slug` (e.g. `4384_falco_stare`), `image` (CDN URL), `description`, `category` (numeric), `license`, `source`, `faves`, `submitted_by`, `width`, `height`, `filesize`. |
| `GET /api/packs` | JSON array of latest 100 packs | Fields: `id`, `name`, `slug`, `description`, `category` (comma tags), `emojis` (comma-separated CDN filenames), `download` (null), `amount`. Member image URL = `https://cdn3.emoji.gg/emojis/<filename>`. |
| `GET /api?request=categories` | JSON object | Numeric category id to name (1 Original Style, 3 Meme, 4 Anime, 17 Animals, ...). |
| `GET /api?request=stats` | error string | Documented but currently returns "Method 'getStats' does not exist." Do not depend on it. |

API agreement (from the developer page): data may be used to extend emoji.gg in apps and bots, not to create a competing emoji-listing service.

There is no stickers API. `/api/stickers` returns the same payload as `/api`. Stickers come from HTML listings below.

## HTML listings (primary source for the full catalog)

- Emojis by tag: `GET https://emoji.gg/emojis/<tag>` (e.g. `cat`, `pepe`, `animated`, `cute`, `anime`, `meme`, `role-icons`). Tag `0` is a real tag.
- Stickers by tag: `GET https://emoji.gg/stickers/<tag>`
- Packs by tag: `GET https://emoji.gg/packs/<tag>`
- Pagination and sort use the site's `&` form: `/emojis/cat&page=2&sort=downloads`. The `?page=` form also works. Sorts seen: `recent` (default), `downloads`, `oldest`, `verified`, `animated`. Paginate until a page adds no new slugs; dedupe by slug.
- Search: `GET /search?q=<query>` (emojis), `GET /search/stickers?q=<query>`, `GET /search/packs?q=<query>`; POST with form field `q` to the same paths also works. Search pagination: `&page=N`. A single-word emoji search may redirect to the tag page (`/search?q=cat` → `/emojis/cat`); follow redirects.
- Cards: each card carries `<img data-src="https://cdn3.emoji.gg/emojis/<id>-<slug>.<ext>" alt="<Name> Emoji">` (stickers use `/stickers/` and `alt="<Name> Sticker"`), a format badge (`.png`/`.gif`), a download-count badge (values like `375`, `27.2K`, `10.7K`), and detail links `/emoji/<id>-<slug>` or `/sticker/<id>-<slug>`. Pack cards (`eg-card-pack`) carry a 6-image mosaic, an `eg-card-title`, an `eg-card-creator`, and `/pack/<id>-<slug>` links.
- The CDN filename stem equals the detail slug (`436154-cat-gun.gif` ↔ `/emoji/436154-cat-gun`). Older items use underscores (`4384_falco_stare.png`).

## Detail pages

- Emoji: `/emoji/<id>-<slug>` · Sticker: `/sticker/<id>-<slug>` · Pack: `/pack/<id>-<slug>`
- Download anchor: `<a class="... item-click download" data-id="<internal>" data-type="emoji|sticker" data-image="<CDN URL>" data-name="<id-slug>">`. The site's own JS fetches `data-image` as a blob and saves it; the CDN URL is the public asset.
- Metadata list: `eg-meta-label`/`eg-meta-value` pairs — Downloads, Filetype (`image/png`), File Size, Dimensions, Category (emojis), Emoji/Sticker/Pack ID, Emojis count (packs, Filetype `file/zip`).
- License block: `<section class="eg-asset-license"><h2>Basic License</h2><p>...</p></section>`; variants include `Basic with credits License`.
- Tags: badge links to `/emojis/<tag>` (or `/stickers/`, `/packs/`) with class `eg-badge eg-bg-primary`.
- Author: `/user/<id>` link; display name appears in `og:description` ("<Name> emoji by <author>. ...").
- Bot command: hidden input `id="discord-bot-slash"` value like `/add type:emoji id:png:19599-kittenpray` (stickers: `/add type:sticker id:61300-seals-kiss`). Embeds: inputs `id="html"` and `id="markdown"`.
- Size buttons (Original/32/64/128px) only change the on-page preview. Resizing is a local job (the CLI uses Pillow).
- Pack detail: member grid of `<a href="/emoji/<slug>"><img src="<CDN>">`. The "Download pack" button opens a login modal for guests; do not bypass it. Download members individually or use the API pack member list.
- Pack search form posts to `/search/packs`; emoji search to `/search`; sticker search to `/search/stickers`.

## CDN and downloads

- Asset hosts: `cdn3.emoji.gg` (`/emojis/`, `/stickers/`, `/avatars/`). Formats: PNG and GIF dominate; validate magic bytes (PNG, GIF87/89, WEBP RIFF, JPEG) before trusting a download.
- Guest download prompts exist on the site ("Login to download more"). The CLI only fetches public page/API assets at a polite pace with caching; it does not log in, solve challenges, or bypass limits. Keep `--delay` at 0.8s or higher and the per-run cap in place.
- Connection behavior observed: Python `urllib` can hit `IncompleteRead` or dropped connections while `curl --http1.1` succeeds. The CLI accepts complete partial bodies and falls back to `curl`. If both fail, wait and retry once; do not hammer.

## Useful fixed URLs

- Developer API docs: https://emoji.gg/developer
- Terms: https://emoji.gg/terms · Copyright/DMCA: https://emoji.gg/content
- Marketplace (premium, streaming-licensed): https://emoji.gg/marketplace
- Sitemaps: https://emoji.gg/sitemap.xml (tag sitemaps for emojis/stickers/packs)
- `robots.txt` returned an empty body on the verification date.
