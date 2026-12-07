# emoji-gg skill

Find, preview, and download stickers, custom emojis, animated emotes, and emoji packs from [emoji.gg](https://emoji.gg) — with platform-ready sizes, a credits/license manifest for every download, and contact sheets so you (or your agent) can pick visually.

A portable [Agent Skill](https://agentskills.io) for Claude Code, Cursor, Codex, Antigravity, Gemini CLI, Copilot, and other skills-compatible agents. The workhorse is one standard-library Python script — no pip installs required (Pillow is optional, for resizing).

[![Meeses_With_Gun](https://cdn3.emoji.gg/stickers/616680-meeses-with-gun.gif)](https://emoji.gg/sticker/616680-meeses-with-gun)
[![Catstrokingit](https://cdn3.emoji.gg/stickers/107169-catstrokingit.gif)](https://emoji.gg/sticker/107169-catstrokingit)
[![Cat_gun](https://cdn3.emoji.gg/emojis/436154-cat-gun.gif)](https://emoji.gg/emoji/436154-cat-gun)
[![KittenPray](https://cdn3.emoji.gg/emojis/19599-kittenpray.png)](https://emoji.gg/emoji/19599-kittenpray)

*Demo assets above are community uploads from emoji.gg; each links to its detail page and license.*

## Install with `npx skills`

```bash
# Into the current project (pick agents interactively)
npx skills add mostafaabdullhuq/emoji-gg-skill --skill emoji-gg

# Globally, for your user account
npx skills add mostafaabdullhuq/emoji-gg-skill --skill emoji-gg -g

# Specific agents, non-interactive
npx skills add mostafaabdullhuq/emoji-gg-skill --skill emoji-gg -a claude-code -a cursor -y

# List what the repo offers first
npx skills add mostafaabdullhuq/emoji-gg-skill --list
```

Update later with `npx skills update`. Then ask your agent:

> Use the emoji-gg skill to find 6 animated cat stickers and show me a contact sheet.

## Install manually

Copy `skills/emoji-gg/` into your agent's skills folder (`.claude/skills/`, `.cursor/skills/`, `.agents/skills/`, `~/.gemini/antigravity/skills/`, …), or run the bundled installer, which knows the per-agent paths and can also write the rules snippet:

```bash
python3 skills/emoji-gg/scripts/install.py --agent claude,cursor,antigravity --scope project --project . --rules
```

## What it does

- **Search & browse** emojis, stickers, and packs by text or tag (`cat`, `pepe`, `animated`, `anime`…), sorted by downloads, animated-only when you want motion
- **Preview** candidates in an HTML contact sheet with a transparency checkerboard
- **Download** at platform-ready sizes — Discord emoji (128px), Discord sticker (320px), Slack, Telegram (512px), WhatsApp (512 WEBP), Twitch, web, or original — with size-limit warnings instead of silent failures
- **Keep credits**: every download writes `manifest.json` + `credits.md` (creator, license, source page, Discord/Slack-safe names, emoji.gg bot `/add` command, markdown/HTML embeds, dimensions, sha256)
- **Packs**: download every member of a pack and zip it locally (the official pack ZIP on emoji.gg is login-gated and is never bypassed)
- **Verify**: re-check downloaded files against the manifest at any time

## Use the CLI directly

```bash
python3 skills/emoji-gg/scripts/emoji_gg.py search "pepe thinking" --type emoji --limit 12 --format md
python3 skills/emoji-gg/scripts/emoji_gg.py tag cat --type sticker --animated --sort downloads --contact-sheet preview.html
python3 skills/emoji-gg/scripts/emoji_gg.py download --query "cute cat" --limit 6 --preset discord-emoji --details --out assets/emojis --contact-sheet
python3 skills/emoji-gg/scripts/emoji_gg.py pack 216688-cats --zip
python3 skills/emoji-gg/scripts/emoji_gg.py detail 19599-kittenpray
python3 skills/emoji-gg/scripts/emoji_gg.py verify --manifest assets/emojis/manifest.json
```

## How it works

- Primary source: emoji.gg HTML search/tag/detail pages (the full catalog). The official legacy API (`/api`, `/api/packs`, `/api?request=categories`) covers packs, categories, and a ~5,450-emoji subset. Full endpoint map: [`skills/emoji-gg/references/endpoints.md`](skills/emoji-gg/references/endpoints.md).
- Polite by design: on-disk cache, 0.8s request pacing, bounded retries with backoff, `curl` fallback for this site's dropped connections, and a 50-download default cap per run (packs included; larger packs report the truncation and need an explicit `--max-downloads` raise).
- Downloads are validated (host allowlist + PNG/GIF/WEBP/JPEG magic bytes + size cap) and deduplicated by sha256. Nothing logs in, solves challenges, or bypasses paywalls or download limits.

## Licensing

emoji.gg assets are community-uploaded, each with its own license block. **Basic License** covers Discord/Slack/platforms where access to the emoji is not charged; **Basic with credits** additionally requires crediting the author (the generated `credits.md` is your record). Paid, commercial, or streaming use needs the creator's permission or a Marketplace license. Details: [`skills/emoji-gg/references/licenses.md`](skills/emoji-gg/references/licenses.md).

This repo's code and docs are MIT (see `LICENSE`). That license does not cover emoji.gg assets.

## Development

```bash
python3 skills/emoji-gg/scripts/test_emoji_gg.py   # offline parser/helper tests (CI runs these)
python3 skills/emoji-gg/scripts/emoji_gg.py search "pepe thinking" --limit 3 --format md   # live smoke
```

Layout: the installable skill lives in `skills/emoji-gg/` (`SKILL.md`, `scripts/`, `references/`, `adapters/`, `examples/`). Edit there; installed copies are derived and refreshed by `npx skills update`.
