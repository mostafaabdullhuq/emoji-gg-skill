# Example prompts

The same asks work in Claude Code, Cursor, Codex, Antigravity, and other Agent-Skills agents once the skill is installed. Naming the skill explicitly ("use the emoji-gg skill") is the most reliable trigger in every agent; most also auto-load it from the description when the ask mentions stickers/emotes/emoji.gg.

## Find and choose

- "Use the emoji-gg skill to find 12 animated cat stickers for Discord and show me a contact sheet to pick from."
  Expected flow: `tag cat --type sticker --animated --sort downloads` or `search "cat" --type sticker --animated`, contact sheet, shortlist with detail links. No download until you pick (or you say "download the top 6").
- "Find a pepe thinking emoji for our Slack."
  Expected flow: `search "pepe thinking"`, top match detail check, download with `--preset slack`, report the Slack-safe name and upload steps.

## Download a set

- "Get me 8 cute anime reaction emojis for my Discord server, animated preferred."
  Expected flow: search/tag with `--animated`, download `--preset discord-emoji --details`, manifest + credits, file list with sizes, Discord upload steps (or bot `/add` commands).
- "Download the cats pack from emoji.gg as a zip."
  Expected flow: `packs cat` to identify it, `pack 216688-cats --zip`, note that members were zipped locally because the official ZIP is login-gated.

## Use a specific asset

- "Add this to our docs: https://emoji.gg/emoji/19599-kittenpray"
  Expected flow: `detail` for metadata/license, markdown embed with attribution link, or download `--preset web` into the docs assets with credits.
- "Is this emoji OK to use in our paid app?" (with a detail URL)
  Expected flow: license check from the detail page, plain answer (Basic = not cleared for charging access; credits variant = attribution duty), Marketplace/permission path. No download presented as cleared.

## Build a sticker set for an app

- "I need 20 reaction stickers for my chat app: happy, sad, angry, love, laugh. Self-host them in assets/stickers with credits."
  Expected flow: one search per emotion, contact sheets, download originals (or `--preset web`), dedupe, single manifest + credits, transparency/size report per file.

## Direct CLI equivalents

```bash
python3 scripts/emoji_gg.py tag cat --type sticker --animated --sort downloads --limit 12 --contact-sheet preview.html
python3 scripts/emoji_gg.py search "pepe thinking" --limit 5 --format md
python3 scripts/emoji_gg.py download --query "cute anime" --animated --limit 8 --preset discord-emoji --details --out assets/emojis --contact-sheet
python3 scripts/emoji_gg.py pack 216688-cats --zip
python3 scripts/emoji_gg.py detail https://emoji.gg/emoji/19599-kittenpray
```
