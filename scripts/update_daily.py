#!/usr/bin/env python3
"""Fetch recent public repository updates and render light/dark Daily Updates SVGs."""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

OWNER = os.environ.get("GITHUB_OWNER", "Hemant9079")
PROFILE_REPO = os.environ.get("PROFILE_REPO", OWNER)
TOKEN = os.environ.get("GITHUB_TOKEN", "")
ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"

THEMES = {
    "light": {
        "card": "#fffdf8",
        "surface": "#efece2",
        "border": "#d4d3c8",
        "ink": "#1e241f",
        "ink_soft": "#4c564f",
        "ink_muted": "#6d756e",
        "accent": "#205540",
        "accent_soft": "#e3ece6",
        "accent_border": "#bfd2c6",
    },
    "dark": {
        "card": "#131c18",
        "surface": "#1a2520",
        "border": "#26342d",
        "ink": "#f2efe6",
        "ink_soft": "#b7c1ba",
        "ink_muted": "#829188",
        "accent": "#72c49e",
        "accent_soft": "#1a3027",
        "accent_border": "#2d4e40",
    },
}

SERIF = "Georgia, 'Times New Roman', serif"
SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace"


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def truncate(text: str, limit: int = 58) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def api_get(path: str):
    url = f"https://api.github.com/{path}"
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"{OWNER}-daily-updates",
            **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {}),
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fmt_date(iso_str: str) -> str:
    try:
        d = dt.datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return d.strftime("%b %d").upper()
    except Exception:
        return iso_str[:10]


def fetch_updates(limit: int = 5) -> list[dict]:
    repos = api_get(f"users/{OWNER}/repos?per_page=100&sort=pushed")
    updates: list[dict] = []
    for repo in repos:
        name = repo.get("name", "")
        if not name or name.lower() == PROFILE_REPO.lower() or repo.get("fork"):
            continue
        branch = repo.get("default_branch") or "main"
        lang = repo.get("language") or "Code"
        pushed = repo.get("pushed_at") or ""
        message = repo.get("description") or f"Updated {branch} branch"
        date_iso = pushed
        try:
            commits = api_get(f"repos/{OWNER}/{name}/commits?sha={branch}&per_page=1")
            if isinstance(commits, list) and commits:
                commit_obj = commits[0].get("commit", {})
                raw_msg = (commit_obj.get("message") or "").splitlines()[0].strip()
                if raw_msg:
                    message = raw_msg
                date_iso = (
                    commit_obj.get("author", {}).get("date")
                    or commit_obj.get("committer", {}).get("date")
                    or pushed
                )
        except (urllib.error.HTTPError, urllib.error.URLError, KeyError):
            pass

        updates.append(
            {
                "repo": name,
                "lang": lang,
                "message": truncate(message, 74),
                "date": fmt_date(date_iso),
                "sort_key": date_iso or pushed,
            }
        )
        if len(updates) >= limit:
            break

    updates.sort(key=lambda x: x["sort_key"], reverse=True)
    return updates[:limit]


def render_svg(theme: str, updates: list[dict], updated_label: str) -> str:
    t = THEMES[theme]
    row_h = 46
    top_y = 66
    height = top_y + len(updates) * row_h + 22

    rows_svg = []
    for i, item in enumerate(updates):
        ry = top_y + i * row_h
        if i > 0:
            rows_svg.append(
                f'<line x1="36" y1="{ry}" x2="1164" y2="{ry}" stroke="{t["border"]}" stroke-width="1"/>'
            )

        # Date column
        rows_svg.append(
            f'<text x="36" y="{ry + 28}" font-family="{MONO}" font-size="11.5" '
            f'font-weight="600" letter-spacing="0.8" fill="{t["ink_muted"]}">{esc(item["date"])}</text>'
        )

        # Small bullet dot
        rows_svg.append(
            f'<circle cx="116" cy="{ry + 24}" r="3.5" fill="{t["accent"]}" opacity="0.85"/>'
        )

        # Repo name
        rows_svg.append(
            f'<text x="134" y="{ry + 28}" font-family="{SANS}" font-size="14" '
            f'font-weight="600" fill="{t["ink"]}">{esc(truncate(item["repo"], 34))}</text>'
        )

        # Commit / update message
        rows_svg.append(
            f'<text x="435" y="{ry + 28}" font-family="{SANS}" font-size="13.5" '
            f'fill="{t["ink_soft"]}">{esc(item["message"])}</text>'
        )

        # Language pill on right
        lang = item["lang"]
        pill_w = max(56, int(round(len(lang) * 7.2 + 22)))
        pill_x = 1164 - pill_w
        rows_svg.append(
            f'<rect x="{pill_x}" y="{ry + 11}" width="{pill_w}" height="24" rx="12" '
            f'fill="{t["accent_soft"]}" stroke="{t["accent_border"]}" stroke-width="1"/>'
        )
        rows_svg.append(
            f'<text x="{pill_x + pill_w / 2:.1f}" y="{ry + 27}" text-anchor="middle" '
            f'font-family="{SANS}" font-size="11.5" font-weight="500" fill="{t["accent"]}">{esc(lang)}</text>'
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{height}" viewBox="0 0 1200 {height}" role="img" aria-label="Recent daily updates across public repositories">
  <rect x="0.75" y="0.75" width="1198.5" height="{height - 1.5}" rx="16" fill="{t["card"]}" stroke="{t["border"]}" stroke-width="1.2"/>

  <text x="36" y="42" font-family="{SERIF}" font-size="26" fill="{t["ink"]}">Daily <tspan font-style="italic" fill="{t["accent"]}">Updates</tspan></text>
  <text x="1164" y="40" text-anchor="end" font-family="{MONO}" font-size="11.5" letter-spacing="1.1" fill="{t["ink_muted"]}">AUTO-UPDATED · {esc(updated_label)}</text>
  <line x1="36" y1="54" x2="1164" y2="54" stroke="{t["border"]}" stroke-width="1"/>

  {"".join(rows_svg)}
</svg>
'''


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    updates = fetch_updates(limit=5)
    updated_label = dt.datetime.now(dt.timezone.utc).strftime("%b %d, %Y").upper()

    for theme in ("light", "dark"):
        out = ASSETS_DIR / f"daily-updates-{theme}.svg"
        out.write_text(render_svg(theme, updates, updated_label), encoding="utf-8")

    print(f"Updated daily-updates SVGs with {len(updates)} entries ({updated_label})")


if __name__ == "__main__":
    main()
