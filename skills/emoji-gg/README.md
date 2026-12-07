# emoji-gg skill

Find, preview, and download stickers, custom emojis, animated emotes, and emoji packs from [emoji.gg](https://emoji.gg) — with platform-ready sizes, a credits/license manifest for every download, and contact sheets so a human (or an agent) can pick visually.

It is a portable [Agent Skill](https://agentskills.io): one `SKILL.md` folder that Claude Code, Cursor, Codex, Antigravity, Gemini CLI, Copilot, Windsurf, Cline, OpenCode, and Muse can all load. The workhorse is a single standard-library Python script — no pip installs required (Pillow is optional, for resizing).

## Install

From this folder:

```bash
# Into a project, for the agents you use (add --rules to also write the rules snippet)
python3 scripts/install.py --agent claude,cursor,antigravity --scope project --project /path/to/repo --rules

# For your user account (all projects)
python3 scripts/install.py --agent claude --scope user

# See what would happen first
python3 scripts/install.py --agent all --scope project --project . --dry-run
```

Manual install is just a copy of this folder into the agent's skills directory:

| Agent | Project folder | User folder |
| --- | --- | --- |
| Claude Code | `.claude/skills/emoji-gg` | `~/.claude/skills/emoji-gg` |
| Cursor | `.cursor/skills/emoji-gg` | `~/.cursor/skills/emoji-gg` |
| Codex | `.agents/skills/emoji-gg` | `~/.agents/skills/emoji-gg` |
| Antigravity | `.agents/skills/emoji-gg` | `~/.gemini/antigravity/skills/emoji-gg` |
| Gemini CLI | `.gemini/skills/emoji-gg` | `~/.gemini/skills/emoji-gg` |
| Copilot | `.github/skills/emoji-gg` | `~/.copilot/skills/emoji-gg` |
| Windsurf | `.windsurf/skills/emoji-gg` | `~/.windsurf/skills/emoji-gg` |
| Cline | `.cline/skills/emoji-gg` | `~/.cline/skills/emoji-gg` |
| OpenCode | `.opencode/skills/emoji-gg` | `~/.config/opencode/skills/emoji-gg` |
| Muse | — | `~/workspace/custom-skills/emoji-gg` |

Paths checked 2026-12-07; agent versions move folders occasionally. If your agent does not discover the skill, check its current docs for the skills path, or paste `adapters/agents-md-snippet.md` into its rules file (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`) — that snippet points the agent at this folder. Cursor users on older versions can also copy `adapters/cursor-emoji-gg.mdc` to `.cursor/rules/emoji-gg.mdc`.

Published at https://github.com/mostafaabdullhuq/emoji-gg-skill — install or update with `npx skills add mostafaabdullhuq/emoji-gg-skill --skill emoji-gg` / `npx skills update`.

Verify: restart the agent, then ask: *"Use the emoji-gg skill to find 6 animated cat stickers and show me a contact sheet."*

## Use it directly (no agent needed)

```bash
python3 scripts/emoji_gg.py search "pepe thinking" --type emoji --limit 12 --format md
python3 scripts/emoji_gg.py tag cat --type sticker --sort downloads --limit 12 --contact-sheet preview.html
python3 scripts/emoji_gg.py detail 19599-kittenpray
python3 scripts/emoji_gg.py download --query "cute cat" --limit 6 --preset discord-emoji --details --out assets/emojis --contact-sheet
python3 scripts/emoji_gg.py pack 216688-cats --zip
python3 scripts/emoji_gg.py packs anime --limit 10
python3 scripts/emoji_gg.py verify --manifest assets/emojis/manifest.json
```

Every download writes `manifest.json` (name, slug, author, license, source page, Discord/Slack-safe names, bot command, embeds, dimensions, sha256) and `credits.md`. Keep both with the assets.

Presets: `original`, `discord-emoji`, `discord-sticker`, `slack`, `telegram`, `whatsapp`, `twitch`, `web`. Resizing uses Pillow when available (`pip install Pillow`); without it, originals are kept and the output says so.

## How it works

- Primary source: emoji.gg HTML search/tag/detail pages (the full catalog). The official legacy API (`/api`, `/api/packs`, `/api?request=categories`) covers packs, categories, and a ~5,450-emoji subset. Details in `references/endpoints.md`.
- Polite by design: on-disk cache (6h listings, 7d details, 24h API, 30d images), 0.8s request pacing, bounded retries with backoff, `curl` fallback, 50-download default cap per run.
- It never bypasses logins, paywalls, or download limits. The official pack ZIP is login-gated; `pack` downloads the public member images and zips them locally, and says so.
- Downloads are validated (host allowlist + PNG/GIF/WEBP/JPEG magic bytes + size cap) and deduplicated by sha256.

## Licensing in one paragraph

emoji.gg assets are community-uploaded, each with its own license block. **Basic License** covers Discord/Slack/platforms where access to the emoji is not charged; **Basic with credits** additionally requires crediting the author (the generated `credits.md` is your record). Paid/commercial/streaming use needs the creator's permission or a Marketplace license. Full guidance: `references/licenses.md`. The skill's own code and docs are MIT (see `LICENSE`); that license does not cover emoji.gg assets.

## Tests

```bash
python3 scripts/test_emoji_gg.py   # offline parser/helper tests
# live smoke (polite, cached):
python3 scripts/emoji_gg.py search "pepe thinking" --limit 3 --format md
python3 scripts/emoji_gg.py download --query "cute cat" --limit 2 --preset discord-emoji --out /tmp/eg-test
python3 scripts/emoji_gg.py verify --manifest /tmp/eg-test/manifest.json
```

## Layout

```
emoji-gg/
├── SKILL.md                  # agent instructions (the skill)
├── README.md                 # this file
├── LICENSE                   # MIT for the skill code/docs only
├── scripts/
│   ├── emoji_gg.py           # search/tag/detail/download/pack CLI (stdlib only)
│   ├── install.py            # cross-agent installer
│   └── test_emoji_gg.py      # offline tests
├── references/
│   ├── endpoints.md          # verified site/API map + parsing notes
│   ├── licenses.md           # asset licensing + attribution
│   └── platform-sizes.md     # presets and upload limits
├── adapters/
│   ├── agents-md-snippet.md  # paste into AGENTS.md / CLAUDE.md / GEMINI.md
│   └── cursor-emoji-gg.mdc   # Cursor rule for versions without skill discovery
└── examples/
    └── prompts.md            # example asks per agent + expected flow
```
