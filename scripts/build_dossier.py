#!/usr/bin/env python3
"""
The Imperial Dossier — V4 Production Generator ("The Museum Monograph")

Pulls LIVE data for StevenDanielL17 via:
  1. GitHub GraphQL API (when GH_TOKEN / GITHUB_TOKEN is set — supports private
     contributions when GH_STATS_TOKEN PAT is configured in Actions secrets).
  2. Public GitHub REST API + public contributions calendar fragment fallback
     (when run locally without a token).

Outputs (100% self-contained pure SVGs; zero <foreignObject>, zero <script>,
zero external font/HTTP requests; full prefers-reduced-motion guards):
  - assets/*.svg                 (13 Dark Obsidian Monograph SVGs)
  - assets/light/*.svg           (13 Daylight Museum Folio SVGs)
  - repo-headers/<slug>-dark.svg & -light.svg  (8 matching 890x180 headers)
  - repo-headers/SNIPPETS.md     (copy-paste <picture> blocks per repo)
"""

from __future__ import annotations

import base64
import datetime as dt
import html as html_lib
import io
import json
import math
import os
import re
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape

ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_DARK = ROOT_DIR / "assets"
ASSETS_LIGHT = ASSETS_DARK / "light"
REPO_HEADERS_DIR = ROOT_DIR / "repo-headers"
REF_PAINTING = ROOT_DIR / "reference" / "napoleon-ref.png"

USERNAME = os.environ.get("GH_USERNAME", "StevenDanielL17")
GH_TOKEN = (
    os.environ.get("GH_TOKEN")
    or os.environ.get("GITHUB_TOKEN")
    or ""
).strip()

SERIF = "Palatino Linotype, Book Antiqua, Palatino, Baskerville, Georgia, Times New Roman, serif"
MONO = "JetBrains Mono, SFMono-Regular, Consolas, Liberation Mono, Menlo, monospace"

# Exact ordered flagship campaign slate + editorial Museum Monograph summaries
FLAGSHIPS = [
    {
        "numeral": "I.",
        "repo": "Detonate",
        "slug": "detonate",
        "display": "Detonate",
        "discipline": "AI SECURITY",
        "fallback_desc": (
            "Isolated microVM chamber probing untrusted MCP "
            "servers with canary secrets for live exfiltration."
        ),
        "fallback_tags": "PYTHON · TS · E2B",
    },
    {
        "numeral": "II.",
        "repo": "Argus",
        "slug": "argus",
        "display": "Argus",
        "discipline": "MARKET INTEL",
        "fallback_desc": (
            "Real-time perpetuals terminal scoring orderbook "
            "pressure, funding extremes, and large trade flow."
        ),
        "fallback_tags": "TS · HTML · JS",
    },
    {
        "numeral": "III.",
        "repo": "pokemon-agent",
        "slug": "pokemon-agent",
        "display": "pokemon-agent",
        "discipline": "AUTONOMOUS AGENT",
        "fallback_desc": (
            "On-chain autonomous agent whose persona and state evolve "
            "dynamically with its Base treasury balance."
        ),
        "fallback_tags": "PYTHON · ON-CHAIN",
    },
    {
        "numeral": "IV.",
        "repo": "sigma86",
        "slug": "sigma86",
        "display": "sigma86",
        "discipline": "SMART VAULT",
        "fallback_desc": (
            "Volatility-aware 1inch smart vault executing timed unwinds "
            "to reduce slippage and MEV exposure."
        ),
        "fallback_tags": "SOLIDITY · TS · PY",
    },
]

DISPATCH_LINKS = [
    ("github", "GitHub", "@StevenDanielL17", "https://github.com/StevenDanielL17"),
    ("linkedin", "LinkedIn", "in/stevendaniell", "https://linkedin.com/in/stevendaniell"),
    ("portfolio", "Portfolio", "vercel.app", "https://my-website-wine-pi-32.vercel.app/"),
    ("email", "Email", "lstevendaniel43@gmail.com", "mailto:lstevendaniel43@gmail.com"),
]

LANG_ABBR = {
    "Python": "PY",
    "TypeScript": "TS",
    "JavaScript": "JS",
    "Solidity": "SOL",
    "HTML": "HTML",
    "CSS": "CSS",
    "Shell": "SH",
    "Dockerfile": "DOCKER",
    "Makefile": "MAKE",
    "PowerShell": "PS",
    "Batchfile": "BAT",
    "Rust": "RUST",
    "Go": "GO",
    "C": "C",
    "C++": "C++",
    "Java": "JAVA",
}

# ── Theme Token Maps (Locked V4 Aesthetics) ───────────────────────────────────
DARK = {
    "name": "dark",
    "void": "#080706",
    "ground": "#0D0A09",
    "plate": "#14100E",
    "warm_shadow": "#1A130F",
    "oxblood": "#1B0D11",
    "ink_primary": "#F6F0E2",
    "ink_secondary": "#B5AEA1",
    "ink_muted": "#9B9482",
    "ink_subtle": "#6E6150",
    "rule": "#4E4333",
    "rule_op": "0.58",
    "mat_rule": "#DEDAD2",
    "mat_op": "0.13",
    "ochre": "#E6CAA9",
    "vermilion": "#9E3424",
    "vermilion_soft": "#814128",
    "vermilion_deep": "#742318",
    "candle_core": "#C89D66",
    "mote": "#E6CAA9",
    "paint_glaze_op": "0.24",
    "paint_ox_op": "0.10",
    "map_bg_center": "#F6F0E2",
    "map_bg_mid": "#ECE4D3",
    "map_bg_edge": "#D8CEBA",
    "map_border": "#4E4333",
    "map_ink_dark": "#2C211B",
    "map_ink": "#4E4333",
    "map_ink_light": "#6E6150",
    "map_trail": "#8E291D",
    "map_tiers": {
        0: ("#E4DAC6", "#CFC3AC", "0.55"),
        1: ("#CBB698", "#B49C7B", "0.60"),
        2: ("#B4805C", "#9A6947", "0.65"),
        3: ("#9B4730", "#7F3522", "0.70"),
        4: ("#782016", "#58150E", "0.80"),
    },
    "left_fade_stops": [
        ("0%", "#080706", "1"),
        ("46%", "#0D0A09", "1"),
        ("56%", "#1A130F", "0.72"),
        ("68%", "#1A130F", "0.16"),
        ("79%", "#1A130F", "0"),
        ("93%", "#1B0D11", "0.08"),
        ("100%", "#0D0A09", "0.88"),
    ],
    "vert_fade_stops": [
        ("0%", "#080706", "0.72"),
        ("12%", "#1A130F", "0.06"),
        ("84%", "#1A130F", "0.08"),
        ("100%", "#080706", "0.88"),
    ],
}

LIGHT = {
    "name": "light",
    "void": "#F6F0E2",
    "ground": "#F6F0E2",
    "plate": "#EFE8D8",
    "warm_shadow": "#E6DBC5",
    "oxblood": "#EAE0CC",
    "ink_primary": "#1A130F",
    "ink_secondary": "#3F342A",
    "ink_muted": "#665A4B",
    "ink_subtle": "#827563",
    "rule": "#4E4333",
    "rule_op": "0.42",
    "mat_rule": "#4E4333",
    "mat_op": "0.18",
    "ochre": "#7D4829",
    "vermilion": "#A33325",
    "vermilion_soft": "#814128",
    "vermilion_deep": "#742318",
    "candle_core": "#D9B98B",
    "mote": "#8F6B3A",
    "paint_glaze_op": "0.06",
    "paint_ox_op": "0.02",
    "map_bg_center": "#FAF6EC",
    "map_bg_mid": "#F2EBDB",
    "map_bg_edge": "#E2D7C1",
    "map_border": "#2C211B",
    "map_ink_dark": "#1A130F",
    "map_ink": "#4E4333",
    "map_ink_light": "#6E6150",
    "map_trail": "#A33325",
    "map_tiers": {
        0: ("#EBE2CF", "#D2C5AC", "0.55"),
        1: ("#D6C1A2", "#BC9F7B", "0.60"),
        2: ("#BE875E", "#A06B44", "0.65"),
        3: ("#A34A31", "#863722", "0.70"),
        4: ("#782016", "#58150E", "0.82"),
    },
    "left_fade_stops": [
        ("0%", "#F6F0E2", "1"),
        ("46%", "#F6F0E2", "1"),
        ("56%", "#F2EBDB", "0.76"),
        ("68%", "#EDE4D0", "0.20"),
        ("79%", "#EDE4D0", "0"),
        ("94%", "#EFE8D8", "0.06"),
        ("100%", "#F6F0E2", "0.78"),
    ],
    "vert_fade_stops": [
        ("0%", "#F6F0E2", "0.58"),
        ("11%", "#F6F0E2", "0.04"),
        ("87%", "#F6F0E2", "0.06"),
        ("100%", "#F6F0E2", "0.72"),
    ],
}


# ── Live GitHub Data Fetchers (GraphQL primary, Public REST fallback) ─────────
def _http_json(url: str, data: bytes | None = None, headers: dict | None = None) -> dict | list:
    hdrs = {"User-Agent": "imperial-dossier-builder"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdrs)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _wrap_two_lines(text: str, max_chars: int = 56) -> tuple[str, str]:
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if len(clean) <= max_chars:
        return clean, ""
    words = clean.split(" ")
    line1: list[str] = []
    for w in words:
        cand = " ".join(line1 + [w])
        if len(cand) <= max_chars:
            line1.append(w)
        else:
            break
    if not line1:
        return clean[:max_chars], clean[max_chars : max_chars * 2]
    rest = " ".join(words[len(line1) :])
    if len(rest) > max_chars + 4:
        rest = rest[: max_chars + 1].rsplit(" ", 1)[0].rstrip(",;:-") + "…"
    return " ".join(line1), rest


def _compute_streaks(day_pairs: list[tuple[str, int]]) -> tuple[int, int]:
    """Returns (current_streak, longest_streak) from chronologically sorted (date, count)."""
    if not day_pairs:
        return 0, 0
    longest = 0
    run = 0
    for _, cnt in day_pairs:
        if cnt > 0:
            run += 1
            if run > longest:
                longest = run
        else:
            run = 0

    # Trailing current streak (allows today=0 if yesterday was active)
    cur = 0
    idx = len(day_pairs) - 1
    if idx >= 0 and day_pairs[idx][1] == 0:
        idx -= 1
    while idx >= 0 and day_pairs[idx][1] > 0:
        cur += 1
        idx -= 1
    return cur, longest


def _build_grid_from_days(day_pairs: list[tuple[str, int]]) -> tuple[list[list[int]], tuple[int, int], int, list[str]]:
    """Aligns chronological (YYYY-MM-DD, count) into 52-53 Sun-Sat columns."""
    # Group into columns starting on Sunday (matching GitHub's native calendar)
    grid: list[list[int]] = []
    col_dates: list[str] = []
    cur_col: list[int] = []
    peak_val = 0
    peak_rc = (0, 0)

    for i, (dstr, cnt) in enumerate(day_pairs):
        d = dt.date.fromisoformat(dstr)
        # Python weekday: Mon=0..Sun=6 -> GitHub row: Sun=0..Sat=6
        gh_row = (d.weekday() + 1) % 7
        if i == 0 and gh_row > 0:
            cur_col = [0] * gh_row
            col_dates.append(dstr)
        elif gh_row == 0:
            if cur_col:
                while len(cur_col) < 7:
                    cur_col.append(0)
                grid.append(cur_col)
            cur_col = []
            col_dates.append(dstr)
        cur_col.append(cnt)
        if cnt > peak_val:
            peak_val = cnt
            peak_rc = (len(grid), gh_row)
    if cur_col:
        while len(cur_col) < 7:
            cur_col.append(0)
        grid.append(cur_col)

    # Keep last 52 columns for exact visual alignment
    if len(grid) > 52:
        offset = len(grid) - 52
        grid = grid[offset:]
        col_dates = col_dates[offset:]
        # Recompute peak inside visible 52-week slice
        peak_val = 0
        peak_rc = (0, 0)
        for c, col_vals in enumerate(grid):
            for r, v in enumerate(col_vals):
                if v > peak_val:
                    peak_val = v
                    peak_rc = (c, r)

    return grid, peak_rc, peak_val, col_dates


def _format_dispatch_date(iso_str: str) -> str:
    try:
        d = dt.datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return d.strftime("%b %Y").upper()
    except Exception:
        return "2026"


def _top_stack_label(lang_names: list[str], fallback: str = "PY · TS · SOL") -> str:
    if not lang_names:
        return fallback
    counts = Counter(lang_names)
    top = [LANG_ABBR.get(name, name.upper()[:4]) for name, _ in counts.most_common(3)]
    return " · ".join(top)


def _format_repo_tags(langs: list[str], fallback: str) -> str:
    if not langs:
        return fallback
    abbrs = []
    for l in langs[:3]:
        a = LANG_ABBR.get(l, l.upper()[:6])
        if a not in abbrs:
            abbrs.append(a)
    return " · ".join(abbrs) if abbrs else fallback


def fetch_live_graphql() -> dict:
    """Official GitHub GraphQL query (requires GH_TOKEN or GITHUB_TOKEN)."""
    query = """
    query($login: String!) {
      user(login: $login) {
        repositories(first: 100, privacy: PUBLIC, ownerAffiliations: OWNER, isFork: false,
                     orderBy: {field: PUSHED_AT, direction: DESC}) {
          totalCount
          nodes {
            name
            pushedAt
            primaryLanguage { name }
          }
        }
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
              }
            }
          }
        }
        r1: repository(name: "Detonate") { stargazerCount forkCount description url pushedAt languages(first: 4, orderBy: {field: SIZE, direction: DESC}) { nodes { name } } }
        r2: repository(name: "Argus") { stargazerCount forkCount description url pushedAt languages(first: 4, orderBy: {field: SIZE, direction: DESC}) { nodes { name } } }
        r3: repository(name: "pokemon-agent") { stargazerCount forkCount description url pushedAt languages(first: 4, orderBy: {field: SIZE, direction: DESC}) { nodes { name } } }
        r4: repository(name: "sigma86") { stargazerCount forkCount description url pushedAt languages(first: 4, orderBy: {field: SIZE, direction: DESC}) { nodes { name } } }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": USERNAME}}).encode("utf-8")
    resp = _http_json(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {GH_TOKEN}",
            "Content-Type": "application/json",
        },
    )
    if "errors" in resp:
        raise RuntimeError(f"GraphQL error: {resp['errors']}")
    u = resp["data"]["user"]

    cal = u["contributionsCollection"]["contributionCalendar"]
    day_pairs = [
        (d["date"], int(d["contributionCount"]))
        for w in cal["weeks"]
        for d in w["contributionDays"]
    ]
    day_pairs.sort(key=lambda x: x[0])
    total_contribs = int(cal["totalContributions"])

    repo_nodes = u["repositories"]["nodes"]
    # Latest pushed repo excluding profile README repo itself for signal clarity
    active_nodes = [r for r in repo_nodes if r["name"].lower() != USERNAME.lower()]
    latest = active_nodes[0] if active_nodes else (repo_nodes[0] if repo_nodes else None)
    latest_name = latest["name"].upper() if latest else "DOSSIER"
    latest_date = _format_dispatch_date(latest["pushedAt"]) if latest else "2026"

    all_langs = [r["primaryLanguage"]["name"] for r in repo_nodes if r.get("primaryLanguage")]
    campaigns = []
    for idx, spec in enumerate(FLAGSHIPS, start=1):
        node = u.get(f"r{idx}") or {}
        langs = [l["name"] for l in (node.get("languages", {}).get("nodes") or [])]
        raw_desc = (node.get("description") or "").strip()
        desc = spec["fallback_desc"] if (not raw_desc or len(raw_desc) > 135) else raw_desc
        campaigns.append({
            **spec,
            "stars": str(node.get("stargazerCount", 0)),
            "forks": str(node.get("forkCount", 0)),
            "url": node.get("url") or f"https://github.com/{USERNAME}/{spec['repo']}",
            "tags": _format_repo_tags(langs, spec["fallback_tags"]),
            "desc": desc,
        })

    return {
        "source": "GraphQL API (authenticated)",
        "total_commits": total_contribs,
        "repo_count": int(u["repositories"]["totalCount"]),
        "primary_stack": _top_stack_label(all_langs),
        "day_pairs": day_pairs,
        "latest_repo": latest_name,
        "latest_date": latest_date,
        "campaigns": campaigns,
    }


def fetch_live_public_fallback() -> dict:
    """Unauthenticated local fallback using public REST API + GitHub calendar HTML."""
    user = _http_json(f"https://api.github.com/users/{USERNAME}")
    repos = _http_json(f"https://api.github.com/users/{USERNAME}/repos?per_page=100&sort=pushed")

    active_repos = [r for r in repos if not r.get("fork") and r["name"].lower() != USERNAME.lower()]
    latest = active_repos[0] if active_repos else (repos[0] if repos else None)
    latest_name = latest["name"].upper() if latest else "DOSSIER"
    latest_date = _format_dispatch_date(latest["pushed_at"]) if latest else "2026"

    all_langs = [r["language"] for r in repos if r.get("language") and not r.get("fork")]
    repo_by_name = {r["name"].lower(): r for r in repos}

    campaigns = []
    for spec in FLAGSHIPS:
        r = repo_by_name.get(spec["repo"].lower(), {})
        langs: list[str] = []
        if r:
            try:
                lang_map = _http_json(f"https://api.github.com/repos/{USERNAME}/{spec['repo']}/languages")
                if isinstance(lang_map, dict):
                    langs = list(lang_map.keys())
            except Exception:
                if r.get("language"):
                    langs = [r["language"]]
        raw_desc = (r.get("description") or "").strip()
        # Use sharp curated editorial line when GitHub description is blank or verbose
        desc = spec["fallback_desc"] if (not raw_desc or len(raw_desc) > 135) else raw_desc
        campaigns.append({
            **spec,
            "stars": str(r.get("stargazers_count", 0)),
            "forks": str(r.get("forks_count", 0)),
            "url": r.get("html_url") or f"https://github.com/{USERNAME}/{spec['repo']}",
            "tags": _format_repo_tags(langs, spec["fallback_tags"]),
            "desc": desc,
        })

    # Parse real public contribution calendar HTML
    req = urllib.request.Request(
        f"https://github.com/users/{USERNAME}/contributions",
        headers={"User-Agent": "Mozilla/5.0"},
    )
    page = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", errors="ignore")
    total_m = re.search(r"([\d,]+)\s+contributions?\s+in the last year", page)
    total_contribs = int(total_m.group(1).replace(",", "")) if total_m else 0

    # Map tooltip ID -> exact count
    tip_counts: dict[str, int] = {}
    for tid, ttext in re.findall(r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]+)</tool-tip>', page):
        t_clean = html_lib.unescape(ttext).strip()
        if "No contribution" in t_clean:
            tip_counts[tid] = 0
        else:
            cm = re.search(r"(\d+)\s+contribution", t_clean)
            tip_counts[tid] = int(cm.group(1)) if cm else 0

    day_pairs: list[tuple[str, int]] = []
    for tag in re.findall(r"<td[^>]*data-date=\"\d{4}-\d{2}-\d{2}\"[^>]*>", page):
        dm = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', tag)
        im = re.search(r'id="([^"]+)"', tag)
        if dm:
            cnt = tip_counts.get(im.group(1), 0) if im else 0
            day_pairs.append((dm.group(1), cnt))
    day_pairs.sort(key=lambda x: x[0])

    if total_contribs == 0:
        total_contribs = sum(c for _, c in day_pairs)

    return {
        "source": "Public REST + Contributions Fragment",
        "total_commits": total_contribs,
        "repo_count": int(user.get("public_repos", len(repos))),
        "primary_stack": _top_stack_label(all_langs),
        "day_pairs": day_pairs,
        "latest_repo": latest_name,
        "latest_date": latest_date,
        "campaigns": campaigns,
    }


def fetch_profile_data() -> dict:
    if GH_TOKEN:
        try:
            return fetch_live_graphql()
        except Exception as exc:
            print(f"[warn] GraphQL fetch failed ({exc}); falling back to public REST.")
    return fetch_live_public_fallback()


# ── Hero Oil Painting Base64 Pipeline ─────────────────────────────────────────
def load_david_painting_data_uri(mode: str, target_w: int = 860) -> str:
    if not REF_PAINTING.exists():
        raise FileNotFoundError(f"Missing original painting reference: {REF_PAINTING}")
    from PIL import Image, ImageEnhance
    with Image.open(REF_PAINTING) as im:
        im = im.convert("RGB")
        if mode == "dark":
            im = ImageEnhance.Brightness(im).enhance(0.92)
            im = ImageEnhance.Contrast(im).enhance(1.06)
            im = ImageEnhance.Color(im).enhance(0.96)
        else:
            im = ImageEnhance.Brightness(im).enhance(1.01)
            im = ImageEnhance.Contrast(im).enhance(1.04)
            im = ImageEnhance.Color(im).enhance(0.92)
        if im.width > target_w:
            nh = int(round(im.height * (target_w / im.width)))
            im = im.resize((target_w, nh), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=85, optimize=True, progressive=True)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/jpeg;base64,{b64}"


# ── 1. Hero Banner (890 x 410) — Locked V4 ────────────────────────────────────
def build_hero_banner(t: dict, data_uri: str) -> str:
    w, h = 890, 410
    img_x = 406
    img_w = w - img_x
    sfx = t["name"]

    left_stops = "\n      ".join(
        f'<stop offset="{o}" stop-color="{c}" stop-opacity="{a}"/>'
        for o, c, a in t["left_fade_stops"]
    )
    vert_stops = "\n      ".join(
        f'<stop offset="{o}" stop-color="{c}" stop-opacity="{a}"/>'
        for o, c, a in t["vert_fade_stops"]
    )
    motes = [
        (82, 318, 1.15, 16.0, -2.0),
        (168, 344, 0.95, 19.0, -9.5),
        (264, 306, 1.25, 14.5, -5.0),
        (332, 336, 0.90, 21.0, -13.0),
    ]
    motes_svg = "\n    ".join(
        f'<circle class="mote" cx="{mx}" cy="{my}" r="{mr}" fill="{t["mote"]}" '
        f'style="animation-duration:{md}s;animation-delay:{mdel}s;"/>'
        for mx, my, mr, md, mdel in motes
    )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="VASCO — Systems Architecture and Applied Engineering">
  <defs>
    <style>
      .eyebrow {{
        font-family: {MONO};
        font-size: 9px;
        font-weight: 500;
        letter-spacing: 0.24em;
        fill: {t["ink_muted"]};
      }}
      .title {{
        font-family: {SERIF};
        font-size: 64px;
        font-weight: 400;
        letter-spacing: 0.22em;
        fill: {t["ink_primary"]};
      }}
      .subtitle {{
        font-family: {MONO};
        font-size: 10px;
        font-weight: 500;
        letter-spacing: 0.22em;
        fill: {t["ochre"]};
        fill-opacity: 0.92;
      }}
      .motto {{
        font-family: {SERIF};
        font-size: 14.5px;
        font-style: italic;
        letter-spacing: 0.04em;
        fill: {t["ink_secondary"]};
      }}
      .caption {{
        font-family: {SERIF};
        font-size: 9px;
        font-style: italic;
        letter-spacing: 0.08em;
        fill: {t["ink_muted"]};
        fill-opacity: 0.78;
      }}
      .candle-breathe {{ animation: candlePulse 8s ease-in-out infinite alternate; }}
      .ripple-layer {{ filter: url(#hb_ripple_{sfx}); }}
      .ink-draw {{
        stroke-dasharray: 76;
        stroke-dashoffset: 30;
        animation: ruleDraw 1.2s cubic-bezier(0.22, 1, 0.36, 1) forwards;
      }}
      .sub-reveal {{ animation: subtleFade 1.1s ease-out both; }}
      .motto-reveal {{ animation: subtleFade 1.3s ease-out 0.15s both; }}
      .mote {{ opacity: 0; animation: moteRise 16s linear infinite; }}
      @keyframes candlePulse {{
        from {{ opacity: {"0.12" if sfx == "dark" else "0.08"}; }}
        to   {{ opacity: {"0.30" if sfx == "dark" else "0.20"}; }}
      }}
      @keyframes ruleDraw {{
        from {{ stroke-dashoffset: 76; }}
        to   {{ stroke-dashoffset: 0; }}
      }}
      @keyframes subtleFade {{
        from {{ opacity: 0.78; }}
        to   {{ opacity: 1; }}
      }}
      @keyframes moteRise {{
        0%   {{ transform: translateY(0px); opacity: 0; }}
        20%  {{ opacity: {"0.40" if sfx == "dark" else "0.32"}; }}
        72%  {{ opacity: {"0.18" if sfx == "dark" else "0.14"}; }}
        100% {{ transform: translateY(-148px); opacity: 0; }}
      }}
      @media (prefers-reduced-motion: reduce) {{
        .candle-breathe, .ink-draw, .sub-reveal, .motto-reveal, .mote {{ animation: none !important; }}
        .ripple-layer {{ filter: none !important; }}
        .face-lock {{ display: none !important; }}
        .ink-draw {{ stroke-dashoffset: 0; }}
        .sub-reveal, .motto-reveal {{ opacity: 1; }}
        .candle-breathe {{ opacity: 0.18; }}
        .mote {{ opacity: 0.16; }}
      }}
    </style>

    <!-- Restrained wind-swept tapestry ripple (cloak & storm sky only; face masked static) -->
    <filter id="hb_ripple_{sfx}" x="-2%" y="-2%" width="104%" height="104%" color-interpolation-filters="sRGB">
      <feTurbulence type="fractalNoise" baseFrequency="0.011 0.022" numOctaves="2" seed="7" result="turb">
        <animate attributeName="baseFrequency"
                 values="0.011 0.022; 0.016 0.030; 0.011 0.022"
                 dur="11s" repeatCount="indefinite"/>
      </feTurbulence>
      <feDisplacementMap in="SourceGraphic" in2="turb" scale="3.0"
                         xChannelSelector="R" yChannelSelector="G"/>
    </filter>

    <!-- Feathered portrait lock mask keeping Napoleon's face, bicorne & stallion head crisp -->
    <radialGradient id="hb_lockFace_{sfx}" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="1"/>
      <stop offset="56%" stop-color="#FFFFFF" stop-opacity="1"/>
      <stop offset="100%" stop-color="#000000" stop-opacity="0"/>
    </radialGradient>
    <mask id="hb_faceMask_{sfx}">
      <rect x="0" y="0" width="{w}" height="{h}" fill="#000000"/>
      <!-- Napoleon face, bicorne, collar & torso core -->
      <ellipse cx="702" cy="112" rx="64" ry="70" fill="url(#hb_lockFace_{sfx})"/>
      <!-- Rearing stallion head & eye -->
      <ellipse cx="596" cy="108" rx="48" ry="44" fill="url(#hb_lockFace_{sfx})"/>
    </mask>

    <linearGradient id="hb_bg_{sfx}" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{t["void"]}"/>
      <stop offset="52%" stop-color="{t["ground"]}"/>
      <stop offset="100%" stop-color="{t["oxblood"]}"/>
    </linearGradient>
    <linearGradient id="hb_leftFade_{sfx}" x1="0" y1="0" x2="1" y2="0">{left_stops}</linearGradient>
    <linearGradient id="hb_vertFade_{sfx}" x1="0" y1="0" x2="0" y2="1">{vert_stops}</linearGradient>
    <radialGradient id="hb_candle_{sfx}" cx="24%" cy="52%" r="38%">
      <stop offset="0%" stop-color="{t["candle_core"]}" stop-opacity="{"0.68" if sfx == "dark" else "0.52"}"/>
      <stop offset="52%" stop-color="{t["vermilion_soft"]}" stop-opacity="{"0.28" if sfx == "dark" else "0.14"}"/>
      <stop offset="100%" stop-color="{t["void"]}" stop-opacity="0"/>
    </radialGradient>
    <clipPath id="hb_clip_{sfx}"><rect x="0" y="0" width="{w}" height="{h}"/></clipPath>
    <clipPath id="hb_paintClip_{sfx}"><rect x="{img_x}" y="0" width="{img_w}" height="{h}"/></clipPath>
    <!-- Single Base64 payload reused across rippled base & static face-lock layers -->
    <image id="hb_paint_{sfx}" href="{data_uri}" x="{img_x}" y="0" width="{img_w}" height="{h}"
           preserveAspectRatio="xMidYMin slice"/>
  </defs>

  <g clip-path="url(#hb_clip_{sfx})">
    <rect width="{w}" height="{h}" fill="url(#hb_bg_{sfx})"/>
    <!-- Base layer: subtle wind-swept tapestry ripple on cloak & storm sky -->
    <g clip-path="url(#hb_paintClip_{sfx})">
      <use class="ripple-layer" href="#hb_paint_{sfx}" filter="url(#hb_ripple_{sfx})"/>
      <!-- Static crisp portrait lock layer over Napoleon's face & Marengo's head -->
      <use class="face-lock" href="#hb_paint_{sfx}" mask="url(#hb_faceMask_{sfx})"/>
    </g>
    <rect x="{img_x}" y="0" width="{img_w}" height="{h}" fill="{t["warm_shadow"]}" fill-opacity="{t["paint_glaze_op"]}"/>
    <rect x="{img_x}" y="0" width="{img_w}" height="{h}" fill="{t["oxblood"]}" fill-opacity="{t["paint_ox_op"]}"/>
    <rect width="{w}" height="{h}" fill="url(#hb_leftFade_{sfx})"/>
    <rect width="{w}" height="{h}" fill="url(#hb_vertFade_{sfx})"/>
    <rect class="candle-breathe" width="{w}" height="{h}" fill="url(#hb_candle_{sfx})"/>
    {motes_svg}
    <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" fill="none" stroke="{t["rule"]}" stroke-width="0.8" stroke-opacity="{t["rule_op"]}"/>
    <rect x="14" y="14" width="{w - 28}" height="{h - 28}" fill="none" stroke="{t["mat_rule"]}" stroke-width="0.45" stroke-opacity="{t["mat_op"]}"/>
    <text x="42" y="42" class="eyebrow">PLATE I  ·  GRAND SAINT-BERNARD</text>
    <g>
      <text x="42" y="182" class="title">VASCO</text>
      <line x1="128" y1="202" x2="344" y2="202" stroke="{t["rule"]}" stroke-width="0.65" stroke-opacity="{t["rule_op"]}"/>
      <line class="ink-draw" x1="44" y1="202" x2="120" y2="202" stroke="{t["vermilion"]}" stroke-width="1.8"/>
      <g class="sub-reveal">
        <text x="44" y="232" class="subtitle">SYSTEMS ARCHITECTURE</text>
        <text x="44" y="250" class="subtitle" style="fill:{t["ink_secondary"]};font-size:9.5px;letter-spacing:0.20em;">APPLIED ENGINEERING  ·  MMXXVI</text>
      </g>
      <text x="44" y="286" class="motto motto-reveal">Discipline in design. Precision in execution.</text>
    </g>
    <text x="42" y="378" class="caption">After J.-L. David, Bonaparte Crossing the Alps (1801)</text>
  </g>
</svg>
'''


# ── 2. Stark Doctrine / Definition Plate (890 x 192) ──────────────────────────
def build_doctrine(t: dict) -> str:
    w, h = 890, 192
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Precision — the refusal to add anything that does not strengthen the structure.">
  <defs>
    <style>
      .word {{ font-family: {SERIF}; font-size: 50px; font-weight: 400; letter-spacing: 0.015em; fill: {t["ink_primary"]}; }}
      .phon {{ font-family: {SERIF}; font-size: 16px; letter-spacing: 0.03em; fill: {t["ink_muted"]}; }}
      .def {{ font-family: {SERIF}; font-size: 15.5px; letter-spacing: 0.015em; fill: {t["ink_secondary"]}; }}
      .meta {{ font-family: {MONO}; font-size: 8.5px; letter-spacing: 0.22em; fill: {t["ink_subtle"]}; }}
      .word-reveal {{ animation: editorialIn 1.1s ease-out both; }}
      .period-settle {{ transform-box: fill-box; transform-origin: center; animation: periodInk 4.2s ease-in-out infinite; }}
      @keyframes editorialIn {{ from {{ opacity: 0.85; }} to {{ opacity: 1; }} }}
      @keyframes periodInk {{
        0%   {{ opacity: 0.78; transform: scale(1); }}
        45%  {{ opacity: 1; transform: scale(1.24); }}
        100% {{ opacity: 0.78; transform: scale(1); }}
      }}
      @media (prefers-reduced-motion: reduce) {{
        .word-reveal, .period-settle {{ animation: none !important; opacity: 1; transform: none; }}
      }}
    </style>
  </defs>
  <rect width="{w}" height="{h}" fill="{t["void"]}"/>
  <line x1="0" y1="0.5" x2="{w}" y2="0.5" stroke="{t["rule"]}" stroke-width="0.65" stroke-opacity="{t["rule_op"]}"/>
  <line x1="0" y1="{h - 0.5}" x2="{w}" y2="{h - 0.5}" stroke="{t["rule"]}" stroke-width="0.65" stroke-opacity="{t["rule_op"]}"/>
  <g class="word-reveal">
    <text x="112" y="88" class="word">Precision</text>
    <text x="114" y="117" class="phon">/prɪˈsɪʒ.ən/  <tspan font-style="italic" fill="{t["ink_secondary"]}">noun</tspan></text>
    <text x="114" y="148" class="def">the refusal to add anything that does not strengthen the structure.</text>
  </g>
  <circle class="period-settle" cx="322" cy="84" r="3.4" fill="{t["vermilion"]}"/>
  <text x="778" y="86" text-anchor="end" class="meta">DOCTRINE  ·  PLATE II</text>
  <line x1="704" y1="98" x2="778" y2="98" stroke="{t["rule"]}" stroke-width="0.6" stroke-opacity="{t["rule_op"]}"/>
  <text x="778" y="116" text-anchor="end" font-family="{SERIF}" font-size="11.5" font-style="italic" fill="{t["ink_muted"]}">No ornament. No noise.</text>
</svg>
'''


# ── 3. Minimal Hairline Ledger Strip (890 x 88) ───────────────────────────────
def build_ledger(t: dict, total_commits: int, repo_count: int,
                 primary_stack: str, current_streak: int, longest_streak: int) -> str:
    w, h = 890, 88
    if current_streak > 0:
        streak_label, streak_val = "ACTIVE STREAK", f"{current_streak} DAY{'S' if current_streak != 1 else ''}"
    else:
        streak_label, streak_val = "PEAK STREAK", f"{longest_streak} DAY{'S' if longest_streak != 1 else ''}"

    metrics = [
        ("CONTRIBUTIONS (12M)", f"{total_commits:,}"),
        ("PUBLIC REPOS", str(repo_count)),
        ("PRIMARY STACK", primary_stack),
        (streak_label, streak_val),
    ]
    col_w = w / 4.0
    cells = []
    for i, (label, value) in enumerate(metrics):
        cx = col_w * i + col_w / 2.0
        val_size = "17.5px" if len(value) > 9 else "23px"
        cells.append(
            f'<text x="{cx:.1f}" y="31" text-anchor="middle" class="lbl">{escape(label)}</text>\n'
            f'  <text x="{cx:.1f}" y="62" text-anchor="middle" style="font-size:{val_size};" class="val">{escape(value)}</text>'
        )
        if i < 3:
            dx = col_w * (i + 1)
            cells.append(
                f'<line x1="{dx:.1f}" y1="20" x2="{dx:.1f}" y2="{h - 20}" '
                f'stroke="{t["rule"]}" stroke-width="0.6" stroke-opacity="{t["rule_op"]}"/>'
            )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Ledger: {total_commits:,} contributions, {repo_count} repos, {escape(primary_stack)}, {escape(streak_val)}">
  <defs>
    <style>
      .lbl {{ font-family: {MONO}; font-size: 8.5px; font-weight: 500; letter-spacing: 0.21em; fill: {t["ink_muted"]}; }}
      .val {{ font-family: {SERIF}; font-weight: 400; letter-spacing: 0.08em; fill: {t["ink_primary"]}; }}
    </style>
  </defs>
  <rect width="{w}" height="{h}" fill="{t["ground"]}"/>
  <line x1="0" y1="0.5" x2="{w}" y2="0.5" stroke="{t["rule"]}" stroke-width="0.65" stroke-opacity="{t["rule_op"]}"/>
  <line x1="0" y1="{h - 0.5}" x2="{w}" y2="{h - 0.5}" stroke="{t["rule"]}" stroke-width="0.65" stroke-opacity="{t["rule_op"]}"/>
  <line x1="426" y1="0.8" x2="464" y2="0.8" stroke="{t["vermilion"]}" stroke-width="1.6"/>
  {"".join(cells)}
</svg>
'''


# ── 4. Gallery-Matted Campaign Plates (432 x 192 each) ────────────────────────
def build_campaign_plate(t: dict, c: dict) -> str:
    w, h = 432, 192
    line1, line2 = _wrap_two_lines(c["desc"], max_chars=56)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Plate {escape(c['numeral'])} {escape(c['display'])}: {escape(c['desc'])}">
  <defs>
    <style>
      .numeral {{ font-family: {SERIF}; font-size: 13.5px; font-style: italic; letter-spacing: 0.08em; fill: {t["vermilion"]}; }}
      .disc {{ font-family: {MONO}; font-size: 8px; letter-spacing: 0.22em; fill: {t["ink_muted"]}; }}
      .proj-title {{ font-family: {SERIF}; font-size: 26px; font-weight: 400; letter-spacing: 0.025em; fill: {t["ink_primary"]}; }}
      .desc {{ font-family: {SERIF}; font-size: 12.8px; letter-spacing: 0.012em; fill: {t["ink_secondary"]}; }}
      .tags {{ font-family: {MONO}; font-size: 8.6px; letter-spacing: 0.16em; fill: {t["ochre"]}; fill-opacity: 0.88; }}
      .stats {{ font-family: {MONO}; font-size: 9.2px; letter-spacing: 0.05em; fill: {t["ink_muted"]}; }}
    </style>
  </defs>
  <rect width="{w}" height="{h}" fill="{t["plate"]}"/>
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" fill="none" stroke="{t["rule"]}" stroke-width="0.75" stroke-opacity="{t["rule_op"]}"/>
  <rect x="9" y="9" width="{w - 18}" height="{h - 18}" fill="none" stroke="{t["mat_rule"]}" stroke-width="0.4" stroke-opacity="{t["mat_op"]}"/>
  <line x1="28" y1="0.8" x2="62" y2="0.8" stroke="{t["vermilion"]}" stroke-width="1.6"/>
  <text x="28" y="38" class="numeral">{escape(c["numeral"])}</text>
  <text x="64" y="37" class="disc">{escape(c["discipline"])}</text>
  <text x="{w - 28}" y="37" text-anchor="end" class="stats">★ {escape(c["stars"])}   ·   ⑂ {escape(c["forks"])}</text>
  <text x="28" y="84" class="proj-title">{escape(c["display"])}</text>
  <line x1="28" y1="98" x2="66" y2="98" stroke="{t["vermilion"]}" stroke-width="1.15"/>
  <text x="28" y="124" class="desc">{escape(line1)}</text>
  <text x="28" y="142" class="desc">{escape(line2)}</text>
  <line x1="28" y1="162" x2="{w - 28}" y2="162" stroke="{t["rule"]}" stroke-width="0.55" stroke-opacity="{t["rule_op"]}"/>
  <text x="28" y="179" class="tags">{escape(c["tags"])}</text>
  <text x="{w - 28}" y="179" text-anchor="end" font-family="{SERIF}" font-size="11.5" fill="{t["ink_muted"]}">↗</text>
</svg>
'''


# ── 4b. Arsenal & Code Plate (890 x 248, Dark + Light) ────────────────────────
def build_arsenal(t: dict) -> str:
    w, h = 890, 248
    items = [
        (36, 128, "I.", "AUTONOMY", "Python · AI Agents · Data Science · Automation"),
        (472, 128, "II.", "SYSTEMS & MARKETS", "Rust · Go · C / C++ · Java · Solidity · Quant"),
        (36, 178, "III.", "INTERFACES", "TypeScript · React · Three.js · UI/UX · Backend"),
        (472, 178, "IV.", "DISCIPLINE", "DevOps · CodeRabbit · History · Philosophy · Literature"),
    ]
    cells = []
    for x, y, num, heading, stack in items:
        cells.append(
            f'<text x="{x}" y="{y}" class="a-num">{escape(num)}</text>'
            f'<text x="{x + 30}" y="{y - 0.5}" class="a-hd">{escape(heading)}</text>'
            f'<text x="{x + 30}" y="{y + 19}" class="a-st">{escape(stack)}</text>'
        )
    cells_svg = "\n  ".join(cells)

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Field Notes — Arsenal and Code: Interface to kernel. Markets to autonomous agents. No single lane.">
  <defs>
    <style>
      .a-meta {{ font-family: {MONO}; font-size: 8.5px; font-weight: 500; letter-spacing: 0.22em; fill: {t["ink_muted"]}; }}
      .a-meta-r {{ font-family: {MONO}; font-size: 8.5px; font-weight: 500; letter-spacing: 0.22em; fill: {t["ink_subtle"]}; }}
      .a-thesis {{ font-family: {SERIF}; font-size: 19.5px; font-weight: 400; letter-spacing: 0.015em; fill: {t["ink_primary"]}; }}
      .a-num {{ font-family: {SERIF}; font-size: 13.5px; font-style: italic; fill: {t["vermilion"]}; }}
      .a-hd {{ font-family: {MONO}; font-size: 9.5px; font-weight: 600; letter-spacing: 0.20em; fill: {t["ink_primary"]}; }}
      .a-st {{ font-family: {MONO}; font-size: 9.2px; letter-spacing: 0.025em; fill: {t["ink_secondary"]}; }}
      .a-maxim {{ font-family: {SERIF}; font-size: 12.6px; font-style: italic; letter-spacing: 0.025em; fill: {t["ink_secondary"]}; }}
    </style>
  </defs>

  <!-- Quiet gallery-matted surface (no heavy boxes) -->
  <rect width="{w}" height="{h}" fill="{t["plate"]}"/>
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" fill="none" stroke="{t["rule"]}" stroke-width="0.75" stroke-opacity="{t["rule_op"]}"/>
  <rect x="10" y="10" width="{w - 20}" height="{h - 20}" fill="none" stroke="{t["mat_rule"]}" stroke-width="0.4" stroke-opacity="{t["mat_op"]}"/>
  <line x1="36" y1="0.8" x2="78" y2="0.8" stroke="{t["vermilion"]}" stroke-width="1.6"/>

  <!-- 1. Top Folio Header -->
  <text x="36" y="34" class="a-meta">FIELD NOTES  ·  ARSENAL &amp; CODE</text>
  <text x="{w - 36}" y="34" text-anchor="end" class="a-meta-r">POLYMATHIC EXECUTION</text>
  <line x1="36" y1="45" x2="{w - 36}" y2="45" stroke="{t["rule"]}" stroke-width="0.55" stroke-opacity="{t["rule_op"]}"/>

  <!-- 2. Thesis Line -->
  <line x1="36" y1="76" x2="64" y2="76" stroke="{t["vermilion"]}" stroke-width="1.5"/>
  <text x="78" y="81.5" class="a-thesis">Interface to kernel. Markets to autonomous agents. No single lane.</text>

  <!-- 3. 2x2 Hairline Matrix -->
  <line x1="36" y1="102" x2="{w - 36}" y2="102" stroke="{t["rule"]}" stroke-width="0.5" stroke-opacity="{t["rule_op"]}"/>
  <line x1="445" y1="112" x2="445" y2="196" stroke="{t["rule"]}" stroke-width="0.55" stroke-opacity="{t["rule_op"]}"/>
  <line x1="36" y1="156" x2="{w - 36}" y2="156" stroke="{t["rule"]}" stroke-width="0.4" stroke-opacity="0.28"/>
  {cells_svg}

  <!-- 4. Bottom Hairline Strip -->
  <line x1="36" y1="208" x2="{w - 36}" y2="208" stroke="{t["rule"]}" stroke-width="0.55" stroke-opacity="{t["rule_op"]}"/>
  <text x="445" y="229" text-anchor="middle" class="a-maxim">“My enemies are many, my equals are none.”<tspan fill="{t["vermilion"]}">  ·  </tspan>Master the whole board.<tspan fill="{t["vermilion"]}">  ·  </tspan>Ship what endures.</text>
</svg>
'''


# ── 5. Animated Antique Bone-Parchment Campaign Survey Map (890 x 334) ────────
def _river_curve(seed: int, y_base: float, amp: float, width: float = 890) -> str:
    pts = []
    steps = 14
    for i in range(steps + 1):
        x = (width / steps) * i
        y = y_base + amp * math.sin(i * 0.62 + seed) + (amp * 0.4) * math.cos(i * 1.15 - seed * 0.7)
        pts.append((x, y))
    d = [f"M {pts[0][0]:.1f},{pts[0][1]:.1f}"]
    for i in range(1, len(pts)):
        px, py = pts[i - 1]
        cx, cy = pts[i]
        d.append(f"Q {px:.1f},{py:.1f} {(px+cx)/2:.1f},{(py+cy)/2:.1f}")
    d.append(f"L {pts[-1][0]:.1f},{pts[-1][1]:.1f}")
    return " ".join(d)


def _contour_loop(cx: float, cy: float, rx: float, ry: float, seed: int) -> str:
    pts = []
    steps = 32
    for i in range(steps):
        ang = (2.0 * math.pi * i) / steps
        wob = 0.16 * (math.sin(ang * 3 + seed) * 0.55 + math.cos(ang * 5 - seed * 0.8) * 0.45)
        pts.append((cx + rx * (1 + wob) * math.cos(ang), cy + ry * (1 + wob) * math.sin(ang)))
    d = [f"M {(pts[-1][0]+pts[0][0])/2:.1f},{(pts[-1][1]+pts[0][1])/2:.1f}"]
    for i in range(len(pts)):
        p0 = pts[i]
        p1 = pts[(i + 1) % len(pts)]
        d.append(f"Q {p0[0]:.1f},{p0[1]:.1f} {(p0[0]+p1[0])/2:.1f},{(p0[1]+p1[1])/2:.1f}")
    d.append("Z")
    return " ".join(d)


def _marching_chevrons(x: float, y: float, angle: float, col: str, count: int = 3) -> str:
    parts = []
    for i in range(count):
        oy = i * 9
        parts.append(
            f'<path d="M -12,{oy + 6} L 0,{oy} L 12,{oy + 6}" fill="none" '
            f'stroke="{col}" stroke-width="2.4" stroke-opacity="0.13" stroke-linecap="square"/>'
        )
    return f'<g transform="translate({x},{y}) rotate({angle})">{"".join(parts)}</g>'


def build_tactical_map(t: dict, grid: list[list[int]], col_dates: list[str],
                       total_commits: int, cur_streak: int, longest_streak: int,
                       peak_val: int, peak_rc: tuple[int, int]) -> str:
    w, h = 890, 334
    sfx = t["name"]
    grid_x0 = 92
    grid_y0 = 104
    cell = 11.4
    gap = 2.8
    step = cell + gap
    num_cols = len(grid)

    contours = []
    for mx, my, rings, seed in [(190, 148, 5, 2), (710, 184, 5, 9), (455, 118, 4, 15)]:
        for k in range(1, rings + 1):
            contours.append(
                f'<path d="{_contour_loop(mx, my, k * 36, k * 18, seed + k)}" '
                f'fill="none" stroke="{t["map_ink_light"]}" stroke-width="0.6" stroke-opacity="0.18"/>'
            )
    rivers = (
        f'<path d="{_river_curve(1.2, 168, 22, w)}" fill="none" stroke="#8C7B63" stroke-width="0.8" stroke-opacity="0.24" stroke-dasharray="4 3"/>'
        f'<path d="{_river_curve(4.1, 130, 16, w)}" fill="none" stroke="#8C7B63" stroke-width="0.65" stroke-opacity="0.18"/>'
    )
    washes = (
        f'<path d="{_contour_loop(268, 152, 86, 48, 5)}" fill="{t["vermilion"]}" fill-opacity="0.065"/>'
        f'<path d="{_contour_loop(650, 160, 108, 54, 11)}" fill="{t["vermilion"]}" fill-opacity="0.07"/>'
        + _marching_chevrons(385, 116, -58, t["vermilion"], 3)
        + _marching_chevrons(512, 198, 44, t["vermilion"], 3)
    )

    # Adaptive tier buckets so both modest and massive commit years render with crisp contrast
    max_scale = max(4, peak_val)
    def tier_for(val: int) -> int:
        if val <= 0:
            return 0
        ratio = val / max_scale
        if ratio <= 0.20:
            return 1
        if ratio <= 0.45:
            return 2
        if ratio <= 0.72:
            return 3
        return 4

    tier_styles = t["map_tiers"]
    rects = []
    waypoints: list[tuple[float, float]] = []
    for bucket_start in range(0, num_cols, 5):
        best_v = 0
        best_xy = None
        for col in range(bucket_start, min(num_cols, bucket_start + 5)):
            for row in range(7):
                val = grid[col][row]
                if val > best_v:
                    best_v = val
                    best_xy = (grid_x0 + col * step + cell / 2.0, grid_y0 + row * step + cell / 2.0)
        if best_xy and best_v > 0:
            waypoints.append(best_xy)

    for col in range(num_cols):
        for row in range(7):
            val = grid[col][row]
            tier = tier_for(val)
            x = grid_x0 + col * step
            y = grid_y0 + row * step
            fill, stroke, sw = tier_styles[tier]
            rects.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="0.6" '
                f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'
            )

    if len(waypoints) >= 2:
        route_d = [f"M {waypoints[0][0]:.1f},{waypoints[0][1]:.1f}"]
        for i in range(1, len(waypoints)):
            x0, y0 = waypoints[i - 1]
            x1, y1 = waypoints[i]
            mx, my = (x0 + x1) / 2.0, (y0 + y1) / 2.0 - (10 if i % 2 == 0 else -10)
            route_d.append(f"Q {mx:.1f},{my:.1f} {x1:.1f},{y1:.1f}")
        trail_path = " ".join(route_d)
    else:
        trail_path = ""

    wp_dots = "\n    ".join(
        f'<circle cx="{wx:.1f}" cy="{wy:.1f}" r="2.2" fill="{t["map_bg_center"]}" stroke="{t["map_trail"]}" stroke-width="1.0" fill-opacity="0.95"/>'
        for wx, wy in waypoints
    )
    trail_len = 1100

    pcol, prow = peak_rc
    px = grid_x0 + pcol * step + cell / 2.0
    py = grid_y0 + prow * step + cell / 2.0

    # Derive real month labels from column dates
    month_svg_parts = []
    last_month = None
    last_x = -99.0
    for col, dstr in enumerate(col_dates):
        try:
            d = dt.date.fromisoformat(dstr)
        except Exception:
            continue
        x = grid_x0 + col * step
        if d.month != last_month and (x - last_x) >= 34:
            month_svg_parts.append(f'<text x="{x:.1f}" y="92" class="axis">{d.strftime("%b")}</text>')
            last_month = d.month
            last_x = x
    month_svg = "\n    ".join(month_svg_parts)

    day_svg = "\n    ".join([
        f'<text x="{grid_x0 - 12}" y="{grid_y0 + 1 * step + 8.6:.1f}" text-anchor="end" class="axis">Mon</text>',
        f'<text x="{grid_x0 - 12}" y="{grid_y0 + 3 * step + 8.6:.1f}" text-anchor="end" class="axis">Wed</text>',
        f'<text x="{grid_x0 - 12}" y="{grid_y0 + 5 * step + 8.6:.1f}" text-anchor="end" class="axis">Fri</text>',
    ])

    crx, cry = 58, 266
    compass_svg = f'''<g transform="translate({crx},{cry})">
      <circle r="21" fill="none" stroke="{t["map_ink"]}" stroke-width="0.7" stroke-opacity="0.72"/>
      <circle r="17" fill="none" stroke="{t["map_ink_light"]}" stroke-width="0.4" stroke-opacity="0.5" stroke-dasharray="2 2"/>
      <polygon points="18,0 0,-2.6 2.2,0 0,2.6" fill="{t["map_ink_dark"]}"/>
      <polygon points="-18,0 0,-2.6 -2.2,0 0,2.6" fill="{t["map_ink_light"]}"/>
      <g class="compass-needle">
        <polygon points="0,-18.5 2.8,0 0,-2.5 -2.8,0" fill="{t["vermilion_deep"]}"/>
        <polygon points="0,18.5 2.8,0 0,2.5 -2.8,0" fill="{t["map_ink"]}"/>
      </g>
      <circle r="1.9" fill="{t["map_bg_center"]}" stroke="{t["map_ink_dark"]}" stroke-width="0.65"/>
      <text x="0" y="-25" text-anchor="middle" font-family="{SERIF}" font-size="8.5" font-style="italic" fill="{t["vermilion_deep"]}">N</text>
      <text x="0" y="31" text-anchor="middle" font-family="{SERIF}" font-size="7" fill="{t["map_ink"]}">S</text>
      <text x="27" y="2.8" text-anchor="middle" font-family="{SERIF}" font-size="7" fill="{t["map_ink"]}">E</text>
      <text x="-27" y="2.8" text-anchor="middle" font-family="{SERIF}" font-size="7" fill="{t["map_ink"]}">W</text>
    </g>'''

    leg_swatches = "\n    ".join(
        f'<rect x="{710 + i * 16}" y="255" width="12" height="12" rx="0.6" '
        f'fill="{tier_styles[i][0]}" stroke="{tier_styles[i][1]}" stroke-width="0.65"/>'
        for i in range(5)
    )
    active_days = sum(1 for col in grid for v in col if v > 0)
    streak_note = f"Streak: {cur_streak}d (peak {longest_streak}d)" if cur_streak > 0 else f"Peak streak: {longest_streak}d"

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Annual Campaign Survey — {total_commits:,} live contributions">
  <defs>
    <style>
      .map-title {{ font-family: {SERIF}; font-size: 20px; font-weight: 400; font-style: italic; letter-spacing: 0.03em; fill: {t["map_ink_dark"]}; }}
      .map-meta {{ font-family: {MONO}; font-size: 8.5px; font-weight: 500; letter-spacing: 0.20em; fill: {t["map_ink"]}; }}
      .axis {{ font-family: {SERIF}; font-size: 9.8px; font-style: italic; letter-spacing: 0.04em; fill: {t["map_ink"]}; }}
      .summary {{ font-family: {SERIF}; font-size: 12.6px; letter-spacing: 0.02em; fill: {t["map_ink_dark"]}; }}
      .sub {{ font-family: {MONO}; font-size: 8px; letter-spacing: 0.14em; fill: {t["map_ink_light"]}; }}
      .march-route {{ stroke-dasharray: {trail_len}; stroke-dashoffset: {trail_len}; animation: routeDraw 10s ease-in-out infinite; }}
      .march-dash-guide {{ stroke-dasharray: 4 4; }}
      .compass-needle {{ transform-origin: 0px 0px; animation: compassDrift 7s ease-in-out infinite alternate; }}
      .peak-ring-a {{ transform-box: fill-box; transform-origin: center; animation: inkPulse 3.8s ease-out infinite; }}
      .peak-ring-b {{ transform-box: fill-box; transform-origin: center; animation: inkPulse 3.8s ease-out 1.2s infinite; }}
      @keyframes routeDraw {{
        0%   {{ stroke-dashoffset: {trail_len}; opacity: 0.0; }}
        8%   {{ opacity: 0.92; }}
        48%  {{ stroke-dashoffset: 0; opacity: 0.92; }}
        84%  {{ stroke-dashoffset: 0; opacity: 0.85; }}
        100% {{ stroke-dashoffset: 0; opacity: 0.0; }}
      }}
      @keyframes compassDrift {{ from {{ transform: rotate(-4deg); }} to {{ transform: rotate(4deg); }} }}
      @keyframes inkPulse {{
        0%   {{ transform: scale(1); opacity: 0.72; }}
        75%  {{ transform: scale(2.3); opacity: 0; }}
        100% {{ transform: scale(2.3); opacity: 0; }}
      }}
      @media (prefers-reduced-motion: reduce) {{
        .march-route, .compass-needle, .peak-ring-a, .peak-ring-b {{ animation: none !important; }}
        .march-route {{ stroke-dashoffset: 0; opacity: 0.78; }}
        .compass-needle {{ transform: rotate(0deg); }}
        .peak-ring-a {{ opacity: 0.55; }}
        .peak-ring-b {{ opacity: 0; }}
      }}
    </style>
    <radialGradient id="pm_bg_{sfx}" cx="50%" cy="46%" r="64%">
      <stop offset="0%" stop-color="{t["map_bg_center"]}"/>
      <stop offset="68%" stop-color="{t["map_bg_mid"]}"/>
      <stop offset="100%" stop-color="{t["map_bg_edge"]}"/>
    </radialGradient>
    <clipPath id="pm_clip_{sfx}"><rect x="10" y="10" width="{w - 20}" height="{h - 20}"/></clipPath>
    <mask id="pm_dashMask_{sfx}">
      <path d="{trail_path}" fill="none" stroke="#FFFFFF" stroke-width="5" stroke-dasharray="5 4" stroke-linecap="round"/>
    </mask>
  </defs>

  <rect width="{w}" height="{h}" fill="url(#pm_bg_{sfx})"/>
  <g clip-path="url(#pm_clip_{sfx})">
    {"".join(contours)}
    {rivers}
    {washes}
  </g>
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" fill="none" stroke="{t["map_border"]}" stroke-width="1"/>
  <rect x="10" y="10" width="{w - 20}" height="{h - 20}" fill="none" stroke="{t["map_ink"]}" stroke-width="0.65" stroke-opacity="0.72"/>
  <rect x="13" y="13" width="{w - 26}" height="{h - 26}" fill="none" stroke="{t["map_ink_light"]}" stroke-width="0.35" stroke-opacity="0.55"/>

  <text x="34" y="46" class="map-title">Fig. IV — Annual Campaign Survey</text>
  <text x="856" y="45" text-anchor="end" class="map-meta">52-WEEK CHRONICLE  ·  LIVE DATA</text>
  <line x1="34" y1="60" x2="856" y2="60" stroke="{t["map_ink"]}" stroke-width="0.65" stroke-opacity="0.55"/>
  <line x1="34" y1="60" x2="96" y2="60" stroke="{t["vermilion_deep"]}" stroke-width="1.6"/>

  {month_svg}
  {day_svg}
  <rect x="{grid_x0 - 5}" y="{grid_y0 - 5}" width="{num_cols * step - gap + 10:.1f}" height="{7 * step - gap + 10:.1f}" fill="{t["map_bg_center"]}" fill-opacity="0.36" stroke="{t["map_ink"]}" stroke-width="0.6" stroke-opacity="0.55"/>
  {"".join(rects)}
  <path class="march-dash-guide" d="{trail_path}" fill="none" stroke="{t["map_trail"]}" stroke-width="1.15" stroke-opacity="0.46"/>
  <g mask="url(#pm_dashMask_{sfx})">
    <path class="march-route" d="{trail_path}" fill="none" stroke="{t["map_trail"]}" stroke-width="2.1" stroke-linecap="round"/>
  </g>
  {wp_dots}
  <circle class="peak-ring-a" cx="{px:.1f}" cy="{py:.1f}" r="6.0" fill="none" stroke="{t["vermilion_deep"]}" stroke-width="1.05"/>
  <circle class="peak-ring-b" cx="{px:.1f}" cy="{py:.1f}" r="6.0" fill="none" stroke="{t["vermilion"]}" stroke-width="0.8"/>
  <circle cx="{px:.1f}" cy="{py:.1f}" r="7.5" fill="none" stroke="{t["vermilion_deep"]}" stroke-width="0.55" stroke-opacity="0.65"/>

  <line x1="34" y1="224" x2="856" y2="224" stroke="{t["map_ink"]}" stroke-width="0.55" stroke-opacity="0.45"/>
  {compass_svg}

  <text x="114" y="252" class="map-meta">CARTOGRAPHIC READOUT</text>
  <text x="114" y="274" class="summary">{total_commits:,} contributions  ·  {active_days} active days  ·  Peak: {peak_val}  ·  {escape(streak_note)}</text>
  <text x="114" y="292" class="sub">SOURCE: GITHUB ({escape(USERNAME.upper())})  ·  WASHES: PARCHMENT TO VERMILION</text>

  <text x="710" y="246" class="map-meta">INTENSITY</text>
  <text x="703" y="264" text-anchor="end" class="axis">light</text>
  {leg_swatches}
  <text x="795" y="264" class="axis">heavy</text>
  <line x1="710" y1="281" x2="824" y2="281" stroke="{t["map_ink"]}" stroke-width="0.7" stroke-opacity="0.6"/>
  <text x="710" y="292" class="sub">0</text>
  <text x="824" y="292" text-anchor="end" class="sub">365 DAYS</text>
</svg>
'''


# ── 6. Clickable Dispatch Plates (210 x 66 each) ──────────────────────────────
def build_dispatch_plate(t: dict, kind: str, label: str, handle: str) -> str:
    w, h = 210, 66
    stroke_col = t["ochre"]
    val_size = "7.7px" if len(handle) > 20 else "8.6px"

    def glyph() -> str:
        if kind == "github":
            return (
                f'<g transform="translate(18,24)" fill="none" stroke="{stroke_col}" stroke-width="1.15" stroke-linecap="round">'
                f'<circle cx="9" cy="9" r="7.6"/>'
                f'<path d="M 6,16 L 6,13 C 4,13.3 3.7,11.6 3.7,11.6 M 9,16.4 L 9,12.8 M 12,16 L 12,13"/>'
                f'<path d="M 6.2,8.6 C 6.2,6.9 7.3,6 9,6 C 10.7,6 11.8,6.9 11.8,8.6 C 11.8,10.1 10.9,11.1 9,11.1 C 7.1,11.1 6.2,10.1 6.2,8.6 Z"/>'
                f'</g>'
            )
        if kind == "linkedin":
            return (
                f'<g transform="translate(18,24)" fill="none" stroke="{stroke_col}" stroke-width="1.15" stroke-linecap="round">'
                f'<rect x="1.5" y="1.5" width="15" height="15" rx="1"/>'
                f'<line x1="5.4" y1="7.5" x2="5.4" y2="13"/>'
                f'<circle cx="5.4" cy="5" r="0.6" fill="{stroke_col}"/>'
                f'<path d="M 9,13 L 9,7.8 M 9,9.6 C 9,7.7 13,7.7 13,9.9 L 13,13"/>'
                f'</g>'
            )
        if kind == "portfolio":
            return (
                f'<g transform="translate(18,24)" fill="none" stroke="{stroke_col}" stroke-width="1.1">'
                f'<circle cx="9" cy="9" r="7.5"/>'
                f'<ellipse cx="9" cy="9" rx="3.4" ry="7.5"/>'
                f'<line x1="1.6" y1="9" x2="16.4" y2="9"/>'
                f'</g>'
            )
        return (
            f'<g transform="translate(18,24)" fill="none" stroke="{stroke_col}" stroke-width="1.15" stroke-linejoin="round">'
            f'<rect x="1.4" y="3.6" width="15.2" height="10.8" rx="0.8"/>'
            f'<path d="M 1.9,4.3 L 9,9.8 L 16.1,4.3"/>'
            f'</g>'
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(label)}: {escape(handle)}">
  <defs>
    <style>
      .d-lbl {{ font-family: {SERIF}; font-size: 14.5px; font-weight: 400; letter-spacing: 0.04em; fill: {t["ink_primary"]}; }}
      .d-val {{ font-family: {MONO}; font-size: {val_size}; letter-spacing: 0.01em; fill: {t["ink_muted"]}; }}
    </style>
  </defs>
  <rect width="{w}" height="{h}" fill="{t["ground"]}"/>
  <line x1="0" y1="0.5" x2="{w}" y2="0.5" stroke="{t["rule"]}" stroke-width="0.65" stroke-opacity="{t["rule_op"]}"/>
  <line x1="0" y1="{h - 0.5}" x2="{w}" y2="{h - 0.5}" stroke="{t["rule"]}" stroke-width="0.65" stroke-opacity="{t["rule_op"]}"/>
  <line x1="0" y1="0.8" x2="26" y2="0.8" stroke="{t["vermilion"]}" stroke-width="1.5"/>
  {glyph()}
  <text x="46" y="30" class="d-lbl">{escape(label)}<tspan fill="{t["vermilion"]}">.</tspan></text>
  <text x="46" y="47" class="d-val">{escape(handle)}</text>
  <text x="{w - 13}" y="37" text-anchor="end" font-family="{SERIF}" font-size="13" fill="{t["ink_subtle"]}">↗</text>
</svg>
'''


# ── 7. Colophon Rule w/ Live "Active Front" Dispatch Line (890 x 52) ──────────
def build_colophon_rule(t: dict, latest_repo: str, latest_date: str) -> str:
    w, h = 890, 52
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Plate V — End of Monograph · Latest Dispatch {escape(latest_repo)} {escape(latest_date)}">
  <defs>
    <style>
      .col {{ font-family: {SERIF}; font-size: 10.5px; font-style: italic; letter-spacing: 0.14em; fill: {t["ink_muted"]}; }}
      .front {{ font-family: {MONO}; font-size: 8px; letter-spacing: 0.24em; fill: {t["ink_subtle"]}; }}
    </style>
  </defs>
  <line x1="16" y1="16" x2="310" y2="16" stroke="{t["rule"]}" stroke-width="0.55" stroke-opacity="{t["rule_op"]}"/>
  <rect x="322" y="14" width="4" height="4" fill="{t["vermilion"]}"/>
  <text x="445" y="19.5" text-anchor="middle" class="col">Plate V  ·  MMXXVI  ·  End of Monograph</text>
  <rect x="564" y="14" width="4" height="4" fill="{t["vermilion"]}"/>
  <line x1="580" y1="16" x2="874" y2="16" stroke="{t["rule"]}" stroke-width="0.55" stroke-opacity="{t["rule_op"]}"/>
  <text x="445" y="39" text-anchor="middle" class="front">LATEST DISPATCH  ·  {escape(latest_repo)}  ·  {escape(latest_date)}</text>
</svg>
'''


# ── 8. Ecosystem Flagship Repo Headers (890 x 180, Dark + Light) ──────────────
def build_repo_header(t: dict, c: dict) -> str:
    w, h = 890, 180
    sfx = t["name"]
    tagline = c["desc"]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(c['display'])} — {escape(tagline)}">
  <defs>
    <style>
      .eyebrow {{ font-family: {MONO}; font-size: 8.5px; letter-spacing: 0.24em; fill: {t["ink_muted"]}; }}
      .numeral {{ font-family: {SERIF}; font-size: 13px; font-style: italic; fill: {t["vermilion"]}; }}
      .title {{ font-family: {SERIF}; font-size: 46px; font-weight: 400; letter-spacing: 0.03em; fill: {t["ink_primary"]}; }}
      .tag {{ font-family: {SERIF}; font-size: 13.5px; font-style: italic; letter-spacing: 0.02em; fill: {t["ink_secondary"]}; }}
      .meta {{ font-family: {MONO}; font-size: 8.8px; letter-spacing: 0.16em; fill: {t["ochre"]}; fill-opacity: 0.90; }}
      .stat {{ font-family: {MONO}; font-size: 8.8px; letter-spacing: 0.10em; fill: {t["ink_muted"]}; }}
      .glow {{ animation: headerBreathe 9s ease-in-out infinite alternate; }}
      @keyframes headerBreathe {{
        from {{ opacity: {"0.10" if sfx == "dark" else "0.06"}; }}
        to   {{ opacity: {"0.24" if sfx == "dark" else "0.14"}; }}
      }}
      @media (prefers-reduced-motion: reduce) {{
        .glow {{ animation: none !important; opacity: 0.14; }}
      }}
    </style>
    <radialGradient id="rh_glow_{c['slug']}_{sfx}" cx="14%" cy="50%" r="44%">
      <stop offset="0%" stop-color="{t["candle_core"]}" stop-opacity="0.65"/>
      <stop offset="55%" stop-color="{t["vermilion_soft"]}" stop-opacity="0.18"/>
      <stop offset="100%" stop-color="{t["void"]}" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <rect width="{w}" height="{h}" fill="{t["ground"]}"/>
  <rect class="glow" width="{w}" height="{h}" fill="url(#rh_glow_{c['slug']}_{sfx})"/>
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" fill="none" stroke="{t["rule"]}" stroke-width="0.8" stroke-opacity="{t["rule_op"]}"/>
  <rect x="11" y="11" width="{w - 22}" height="{h - 22}" fill="none" stroke="{t["mat_rule"]}" stroke-width="0.4" stroke-opacity="{t["mat_op"]}"/>
  <line x1="36" y1="0.8" x2="92" y2="0.8" stroke="{t["vermilion"]}" stroke-width="1.8"/>

  <text x="36" y="40" class="numeral">{escape(c["numeral"])}</text>
  <text x="64" y="39" class="eyebrow">{escape(c["discipline"])}  ·  {escape(USERNAME.upper())}</text>
  <text x="{w - 36}" y="39" text-anchor="end" class="stat">★ {escape(c["stars"])}   ·   ⑂ {escape(c["forks"])}</text>

  <text x="36" y="98" class="title">{escape(c["display"])}<tspan fill="{t["vermilion"]}">.</tspan></text>
  <text x="38" y="124" class="tag">{escape(tagline)}</text>

  <line x1="36" y1="142" x2="{w - 36}" y2="142" stroke="{t["rule"]}" stroke-width="0.55" stroke-opacity="{t["rule_op"]}"/>
  <text x="36" y="159" class="meta">{escape(c["tags"])}</text>
  <text x="{w - 36}" y="159" text-anchor="end" class="stat">THE IMPERIAL DOSSIER  ·  MMXXVI</text>
</svg>
'''


def emit_theme(theme: dict, out_dir: Path, data: dict, grid: list[list[int]],
               col_dates: list[str], cur_streak: int, longest_streak: int,
               peak_val: int, peak_rc: tuple[int, int]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    data_uri = load_david_painting_data_uri(theme["name"], target_w=860)

    files = {
        "hero-banner.svg": build_hero_banner(theme, data_uri),
        "doctrine.svg": build_doctrine(theme),
        "ledger.svg": build_ledger(
            theme, data["total_commits"], data["repo_count"],
            data["primary_stack"], cur_streak, longest_streak
        ),
        "arsenal.svg": build_arsenal(theme),
        "tactical-map.svg": build_tactical_map(
            theme, grid, col_dates, data["total_commits"],
            cur_streak, longest_streak, peak_val, peak_rc
        ),
        "colophon-rule.svg": build_colophon_rule(theme, data["latest_repo"], data["latest_date"]),
    }
    for i, c in enumerate(data["campaigns"], start=1):
        files[f"campaign-{i}.svg"] = build_campaign_plate(theme, c)
    for kind, label, handle, _ in DISPATCH_LINKS:
        files[f"dispatch-{kind}.svg"] = build_dispatch_plate(theme, kind, label, handle)

    for name, content in files.items():
        (out_dir / name).write_text(content, encoding="utf-8")
    print(f"[{theme['name'].upper()}] Wrote {len(files)} SVGs to {out_dir}")


def emit_repo_headers(data: dict) -> None:
    REPO_HEADERS_DIR.mkdir(parents=True, exist_ok=True)
    raw_base = f"https://raw.githubusercontent.com/{USERNAME}/{USERNAME}/main/repo-headers"
    snippets = [
        "# Ecosystem Repository Header Snippets\n",
        "Paste the matching `<picture>` block at the top of each flagship repository's `README.md`.\n",
        "All SVGs are hosted from your profile repo (`main/repo-headers/`), self-contained, and switch automatically between GitHub Dark and Light modes.\n",
    ]
    for c in data["campaigns"]:
        slug = c["slug"]
        (REPO_HEADERS_DIR / f"{slug}-dark.svg").write_text(build_repo_header(DARK, c), encoding="utf-8")
        (REPO_HEADERS_DIR / f"{slug}-light.svg").write_text(build_repo_header(LIGHT, c), encoding="utf-8")
        snippets.append(f"\n---\n\n## {c['numeral']} {c['display']} (`{USERNAME}/{c['repo']}`)\n")
        snippets.append("```html\n<picture>\n")
        snippets.append(f'  <source media="(prefers-color-scheme: dark)" srcset="{raw_base}/{slug}-dark.svg" />\n')
        snippets.append(f'  <source media="(prefers-color-scheme: light)" srcset="{raw_base}/{slug}-light.svg" />\n')
        snippets.append(f'  <img alt="{c["display"]} — {c["discipline"]}" src="{raw_base}/{slug}-light.svg" width="100%" />\n')
        snippets.append("</picture>\n```\n")
    (REPO_HEADERS_DIR / "SNIPPETS.md").write_text("".join(snippets), encoding="utf-8")
    print(f"[HEADERS] Wrote 8 repo header SVGs + SNIPPETS.md to {REPO_HEADERS_DIR}")


def main() -> None:
    data = fetch_profile_data()
    cur_streak, longest_streak = _compute_streaks(data["day_pairs"])
    grid, peak_rc, peak_val, col_dates = _build_grid_from_days(data["day_pairs"])

    print(
        f"[LIVE] {data['source']} | {data['total_commits']:,} contribs | "
        f"{data['repo_count']} repos | stack={data['primary_stack']} | "
        f"streak={cur_streak}d (peak {longest_streak}d) | "
        f"latest={data['latest_repo']} ({data['latest_date']})"
    )
    for c in data["campaigns"]:
        print(f"  {c['numeral']} {c['repo']}: ★{c['stars']} ⑂{c['forks']} | {c['tags']}")

    emit_theme(DARK, ASSETS_DARK, data, grid, col_dates, cur_streak, longest_streak, peak_val, peak_rc)
    emit_theme(LIGHT, ASSETS_LIGHT, data, grid, col_dates, cur_streak, longest_streak, peak_val, peak_rc)
    emit_repo_headers(data)


if __name__ == "__main__":
    main()
