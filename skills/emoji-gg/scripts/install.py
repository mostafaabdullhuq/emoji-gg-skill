#!/usr/bin/env python3
"""Install the emoji-gg skill into one or more agents' skills folders.

Standard library only. Copies this skill folder (SKILL.md + scripts +
references) to the folder each agent scans. Paths verified against the
Agent Skills ecosystem on 2026-12-07; agent versions vary, so the installer
prints the target and a verification step instead of promising auto-load.

Examples:
  python3 install.py --agent claude --scope project --project .
  python3 install.py --agent cursor,antigravity --scope user
  python3 install.py --agent all --scope project --project /path/to/repo --rules
  python3 install.py --agent claude --scope user --dry-run
"""
from __future__ import annotations

import argparse
import shutil
import sys
import time
from pathlib import Path

SKILL_SRC = Path(__file__).resolve().parent.parent
IGNORE = shutil.ignore_patterns("__pycache__", ".cache", "*.pyc", "emoji-gg-downloads")
MARK_START = "<!-- emoji-gg-skill:start -->"
MARK_END = "<!-- emoji-gg-skill:end -->"

# agent -> (project skills dir, user skills dir, rules file or None)
AGENTS = {
    "claude": (".claude/skills", "~/.claude/skills", "CLAUDE.md"),
    "cursor": (".cursor/skills", "~/.cursor/skills", "AGENTS.md"),
    "codex": (".agents/skills", "~/.agents/skills", "AGENTS.md"),
    "antigravity": (".agents/skills", "~/.gemini/antigravity/skills", "AGENTS.md"),
    "gemini": (".gemini/skills", "~/.gemini/skills", "GEMINI.md"),
    "copilot": (".github/skills", "~/.copilot/skills", "AGENTS.md"),
    "windsurf": (".windsurf/skills", "~/.windsurf/skills", "AGENTS.md"),
    "cline": (".cline/skills", "~/.cline/skills", "AGENTS.md"),
    "opencode": (".opencode/skills", "~/.config/opencode/skills", "AGENTS.md"),
    "muse": (None, "~/workspace/custom-skills", None),
}

SNIPPET = f"""{MARK_START}
## emoji-gg skill

When the user asks for stickers, custom emojis, animated emotes, reaction
images, or emoji packs (especially from emoji.gg, or for Discord, Slack,
Telegram, WhatsApp, or Twitch), load the `emoji-gg` skill and follow it:
search first, show a contact sheet when the user should choose visually,
download with `scripts/emoji_gg.py`, and always keep the generated
`manifest.json` + `credits.md` with the assets. Check each item's license
on its detail page before any paid, commercial, or streaming use.
{MARK_END}
"""


def target_dir(agent: str, scope: str, project: Path) -> Path | None:
    proj, user, _ = AGENTS[agent]
    if scope == "user":
        return Path(user).expanduser() / "emoji-gg"
    if proj is None:
        return None
    return project / proj / "emoji-gg"


def copy_skill(dest: Path, dry_run: bool, force: bool, link: bool) -> str:
    if dest.resolve() == SKILL_SRC.resolve():
        return "already installed here (source == target)"
    backup_note = ""
    if dest.exists() or dest.is_symlink():
        if not force:
            return f"exists, skipped (pass --force to replace; the old copy is kept as a timestamped backup): {dest}"
        if not dry_run:
            # Never delete an existing install: move it aside so --force is reversible.
            stamp = time.strftime("%Y%m%d-%H%M%S")
            backup = dest.with_name(dest.name + f".bak-{stamp}")
            n = 1
            while backup.exists() or backup.is_symlink():
                backup = dest.with_name(dest.name + f".bak-{stamp}-{n}")
                n += 1
            dest.rename(backup)
            backup_note = f" (previous copy backed up to {backup})"
    if dry_run:
        return f"would {'link' if link else 'copy'} -> {dest}" + (" (existing copy would be backed up first)" if force and (dest.exists() or dest.is_symlink()) else "")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if link:
        dest.symlink_to(SKILL_SRC, target_is_directory=True)
        return f"linked -> {dest}{backup_note}"
    shutil.copytree(SKILL_SRC, dest, ignore=IGNORE)
    return f"copied -> {dest}{backup_note}"


def apply_rules(agent: str, scope: str, project: Path, dry_run: bool) -> str | None:
    _, _, rules = AGENTS[agent]
    if rules is None or scope != "project":
        return None
    path = project / rules
    if dry_run:
        return f"would update snippet in {path}"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    if MARK_START in text and MARK_END in text:
        pre, rest = text.split(MARK_START, 1)
        _, post = rest.split(MARK_END, 1)
        text = pre + SNIPPET + post
    else:
        text = (text.rstrip() + "\n\n" + SNIPPET) if text.strip() else SNIPPET
    path.write_text(text, encoding="utf-8")
    return f"snippet written to {path}"


def apply_cursor_rule(project: Path, dry_run: bool) -> str:
    src = SKILL_SRC / "adapters" / "cursor-emoji-gg.mdc"
    dest = project / ".cursor" / "rules" / "emoji-gg.mdc"
    if dry_run:
        return f"would copy Cursor rule -> {dest}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dest)
    return f"Cursor rule copied -> {dest}"


def main() -> int:
    p = argparse.ArgumentParser(description="Install the emoji-gg skill into agent skills folders.")
    p.add_argument("--agent", required=True, help="Comma list: claude,cursor,codex,antigravity,gemini,copilot,windsurf,cline,opencode,muse,all")
    p.add_argument("--scope", choices=("project", "user"), default="project")
    p.add_argument("--project", default=".", help="Project folder for project scope")
    p.add_argument("--rules", action="store_true", help="Also write the AGENTS.md/CLAUDE.md/GEMINI.md snippet (and Cursor .mdc rule)")
    p.add_argument("--link", action="store_true", help="Symlink instead of copy (single source of truth)")
    p.add_argument("--force", action="store_true", help="Replace an existing install")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    agents = list(AGENTS) if args.agent.strip() == "all" else [a.strip().lower() for a in args.agent.split(",") if a.strip()]
    unknown = [a for a in agents if a not in AGENTS]
    if unknown:
        print(f"error: unknown agent(s): {', '.join(unknown)}. Known: {', '.join(AGENTS)}", file=sys.stderr)
        return 2
    project = Path(args.project).expanduser().resolve()
    print(f"Source skill: {SKILL_SRC}")
    for agent in agents:
        dest = target_dir(agent, args.scope, project)
        if dest is None:
            print(f"{agent}: no project-scope folder; use --scope user")
            continue
        print(f"{agent}: {copy_skill(dest, args.dry_run, args.force, args.link)}")
        if args.rules:
            msg = apply_rules(agent, args.scope, project, args.dry_run)
            if msg:
                print(f"  {msg}")
            if agent == "cursor" and args.scope == "project":
                print(f"  {apply_cursor_rule(project, args.dry_run)}")
    print("\nVerify: restart the agent (or start a new session), list its skills if it supports that,")
    print("then ask: \"Use the emoji-gg skill to find 6 animated cat stickers and show me a contact sheet.\"")
    print("If the agent does not discover the folder, check its current docs for the skills path and re-run with that agent's folder, or paste adapters/agents-md-snippet.md into its rules file.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
