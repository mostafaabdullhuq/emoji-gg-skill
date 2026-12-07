# Platform sizes and CLI presets

The CLI preset resizes with Pillow (transparent square padding, GIF animation preserved). Without Pillow it keeps the original file and warns. Limits below are the platforms' commonly documented upload constraints; the CLI warns when a file exceeds the preset's byte limit but never silently degrades quality to force a fit.

| Preset | Output | Limit | Use |
| --- | --- | --- | --- |
| `original` | as published | none | Archival, design work, unknown destination |
| `discord-emoji` | 128x128, original format | 256 KB | Discord custom emoji (PNG/GIF) |
| `discord-sticker` | 320x320, original format | 512 KB | Discord sticker (PNG/GIF/APNG) |
| `slack` | 128x128, original format | 128 KB | Slack custom emoji (PNG/GIF/JPG) |
| `telegram` | 512x512 PNG | — | Telegram static sticker. Animated Telegram stickers need WEBM/TGS; this skill does not convert, so animated sources flatten with a warning |
| `whatsapp` | 512x512 WEBP | 500 KB | WhatsApp sticker (static target is 100 KB; the CLI warns above 500 KB — check the warning and reduce quality externally if needed) |
| `twitch` | 112x112 PNG | — | Twitch emote (112px master; Twitch derives 56/28) |
| `web` | 256x256, original format | none | Websites, apps, docs, chatbots |

Notes:

- `--size N` overrides the square size while keeping the preset's format/limit behavior.
- GIFs resized for a non-GIF preset flatten to the first frame and say so in `warnings`.
- Discord and Slack names: lowercase letters, numbers, underscores, max 32 characters. Use `discord_name`/`slack_name` from the manifest.
- Upload paths: Discord — Server Settings → Emoji (or Stickers) → Upload, or the emoji.gg bot command from the detail output. Slack — workspace menu → Customize → Add custom emoji. Telegram — send the 512px files to the @Stickers bot flow. WhatsApp — import through a sticker-maker app that accepts 512x512 WEBP.
