#!/usr/bin/env python3
"""Builds the profile README: five animated SVG cards from live GitHub data.

  solar.svg     you are the sun: languages orbit as planets, repos as moons, pushes as comets
  projects.svg  PROJECTS.LIST – pinned repos as a 2x2 grid with language rings
  shooter.svg   CONTRIB.SHOOTER – a ship clears the contribution grid day by day and keeps score
  stats.svg     Profile Signal – stars, contributions, repos, followers
  social-*.svg  GitHub + LinkedIn pills (two halves of one card, one link each)

Run locally:  python3 scripts/generate_profile.py   (uses GITHUB_TOKEN or `gh auth token`)
In Actions:   .github/workflows/readme.yml runs it daily.
"""
import base64
import datetime as dt
import html
import json
import math
import os
import random
import subprocess
import sys
import urllib.request

LOGIN = "Vaios-Pechlevanidis"
LINKEDIN = "https://www.linkedin.com/in/vaios-pechlevanidis-173ba0287/"
FALLBACK_DESC = "No description provided."
# Repos shown in PROJECTS.LIST, in this order. Empty list = your pinned repos.
FEATURED = ["BLOOM-GATHER", "EPA-Bachelorprojekt", "Bachelorarbeit-EPA", "IntelligentUserInterfaces"]

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ASSETS = os.path.join(ROOT, "assets", "profile")
W = 840

# ------------------------------------------------------------------ palette
BG = "#0a0d13"
PANEL = "#0e141f"
EDGE = "#2b4a72"
INNER = "#33598a"
TEXT = "#f0f6fc"
MUTED = "#8b949e"
ACCENT = "#58a6ff"
BLUE_GLOW = "#2f6fd6"
GREEN_GLOW = "#2ea043"
PURPLE_GLOW = "#8957e5"
TEAL_GLOW = "#1b8fa8"
STAT_COLORS = ["#6cb6ff", "#4fd1e8", "#a371f7", "#56d364"]
GRID_EMPTY = "#161b22"
GRID_GREEN = ["#0e4429", "#006d32", "#26a641", "#39d353"]
SANS = "Inter,-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
MONO = "'JetBrains Mono',ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,monospace"
OCTOCAT = ("M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49"
           "-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82"
           ".72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15"
           "-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82"
           " 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48"
           " 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z")

QUERY = """
query($login: String!) {
  user(login: $login) {
    login name bio location avatarUrl url
    followers { totalCount }
    pinnedItems(first: 6, types: REPOSITORY) { nodes { ... on Repository { name } } }
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false, first: 100,
                 orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes {
        name description url stargazerCount pushedAt
        primaryLanguage { name color }
        languages(first: 6, orderBy: {field: SIZE, direction: DESC}) {
          totalSize edges { size node { name color } }
        }
      }
    }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { contributionCount date } }
      }
    }
  }
}
"""


# ------------------------------------------------------------------ data
def token():
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if tok:
        return tok
    try:
        return subprocess.check_output(["gh", "auth", "token"], text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        sys.exit("Set GITHUB_TOKEN (or log in with the gh CLI).")


def fetch():
    body = json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql", data=body,
        headers={"Authorization": f"bearer {token()}", "User-Agent": "profile-readme"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)
    if data.get("errors"):
        sys.exit(json.dumps(data["errors"], indent=2))
    return data["data"]["user"]


def avatar_data_uri(url):
    """GitHub serves README SVGs through a proxy that blocks external images, so inline it."""
    sep = "&" if "?" in url else "?"
    req = urllib.request.Request(f"{url}{sep}s=200", headers={"User-Agent": "profile-readme"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        mime = resp.headers.get_content_type() or "image/png"
        return f"data:{mime};base64,{base64.b64encode(resp.read()).decode()}"


def summarize(u):
    repos = u["repositories"]["nodes"]
    langs, colors = {}, {}
    for r in repos:
        for e in r["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
            colors[e["node"]["name"]] = e["node"]["color"] or MUTED
    lang_total = sum(langs.values()) or 1
    by_name = {r["name"]: r for r in repos}
    names = FEATURED or [p["name"] for p in u["pinnedItems"]["nodes"] if p]
    featured = [by_name[n] for n in names if n in by_name]
    for r in repos:
        if len(featured) >= 4:
            break
        if r not in featured and r["name"] != LOGIN:
            featured.append(r)
    cal = u["contributionsCollection"]["contributionCalendar"]
    return {
        "login": u["login"].lower(),
        "name": u["name"] or u["login"],
        "bio": " ".join((u["bio"] or "").split()),
        "url": u["url"],
        "avatar": avatar_data_uri(u["avatarUrl"]),
        "followers": u["followers"]["totalCount"],
        "repos": u["repositories"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in repos),
        "contributions": cal["totalContributions"],
        "weeks": cal["weeks"],
        "languages": [n for n, _ in sorted(langs.items(), key=lambda kv: -kv[1])],
        "lang_shares": [(n, v * 100 / lang_total, colors[n])
                        for n, v in sorted(langs.items(), key=lambda kv: -kv[1])],
        "repo_nodes": repos,
        "featured": featured[:4],
    }


# ------------------------------------------------------------------ helpers
def esc(s):
    return html.escape(str(s), quote=True)


def text_w(s, size, mono=False, bold=False):
    return len(s) * size * (0.6 if mono else (0.6 if bold else 0.55))


def clip(s, size, width, mono=False, bold=False):
    if text_w(s, size, mono, bold) <= width:
        return s
    while s and text_w(s + "…", size, mono, bold) > width:
        s = s[:-1]
    return s.rstrip() + "…"


def wrap(s, size, width, lines, mono=False):
    words, out, cur = s.split(), [], ""
    for w in words:
        nxt = f"{cur} {w}".strip()
        if text_w(nxt, size, mono) <= width:
            cur = nxt
            continue
        out.append(cur)
        cur = w
        if len(out) == lines:
            break
    if len(out) < lines and cur:
        out.append(cur)
    if " ".join(out) != " ".join(words):
        out[-1] = clip(out[-1] + "…", size, width, mono)
    return [line for line in out if line]


def ago(iso):
    days = (dt.datetime.now(dt.timezone.utc)
            - dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))).days
    if days < 1:
        return "today"
    if days < 30:
        return f"{days}d ago"
    if days < 365:
        return f"{days // 30}mo ago"
    return f"{days // 365}y ago"


STYLE = f"""<style>
  .s{{font-family:{SANS}}} .m{{font-family:{MONO}}}
  .fade{{opacity:0;animation:fade .8s ease-out forwards}}
  .grow{{transform-box:fill-box;transform-origin:left center;transform:scaleX(0);animation:grow 1.2s cubic-bezier(.2,.8,.2,1) forwards}}
  .blink{{animation:blink 1.05s steps(1) infinite}}
  @keyframes fade{{from{{opacity:0;transform:translateY(5px)}}to{{opacity:1;transform:none}}}}
  @keyframes grow{{to{{transform:scaleX(1)}}}}
  @keyframes blink{{50%{{opacity:0}}}}
  @media (prefers-reduced-motion:reduce){{
    .fade{{opacity:1!important;animation:none!important}}
    .grow{{transform:none!important;animation:none!important}}
    .blink{{animation:none!important}}
  }}
</style>"""


def frame(h, body, label, inner=True):
    """Dark card with blue rim, soft aurora glows and an inner panel."""
    panel = (f'<rect x="20.5" y="20.5" width="{W - 41}" height="{h - 41}" rx="14" fill="{PANEL}" '
             f'fill-opacity=".35" stroke="{INNER}" stroke-opacity=".75"/>') if inner else ""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{W}" height="{h}" viewBox="0 0 {W} {h}" role="img" aria-label="{esc(label)}">
<title>{esc(label)}</title>
{STYLE}
<defs>
  <radialGradient id="gb" cx="25%" cy="0%" r="45%"><stop offset="0" stop-color="{BLUE_GLOW}" stop-opacity=".45"/><stop offset="1" stop-color="{BLUE_GLOW}" stop-opacity="0"/></radialGradient>
  <radialGradient id="gg" cx="78%" cy="0%" r="40%"><stop offset="0" stop-color="{GREEN_GLOW}" stop-opacity=".2"/><stop offset="1" stop-color="{GREEN_GLOW}" stop-opacity="0"/></radialGradient>
  <radialGradient id="gp" cx="58%" cy="108%" r="40%"><stop offset="0" stop-color="{PURPLE_GLOW}" stop-opacity=".38"/><stop offset="1" stop-color="{PURPLE_GLOW}" stop-opacity="0"/></radialGradient>
  <radialGradient id="gt" cx="104%" cy="62%" r="32%"><stop offset="0" stop-color="{TEAL_GLOW}" stop-opacity=".32"/><stop offset="1" stop-color="{TEAL_GLOW}" stop-opacity="0"/></radialGradient>
  <clipPath id="clip"><rect width="{W}" height="{h}" rx="18"/></clipPath>
</defs>
<g clip-path="url(#clip)">
  <rect width="{W}" height="{h}" fill="{BG}"/>
  <rect width="{W}" height="{h}" fill="url(#gb)"/><rect width="{W}" height="{h}" fill="url(#gg)"/>
  <rect width="{W}" height="{h}" fill="url(#gp)"/><rect width="{W}" height="{h}" fill="url(#gt)"/>
</g>
<rect x=".75" y=".75" width="{W - 1.5}" height="{h - 1.5}" rx="18" fill="none" stroke="{EDGE}" stroke-width="1.5"/>
{panel}
{body}
</svg>
"""


# ------------------------------------------------------------------ cards
LANG_ABBR = {"Python": "Py", "JavaScript": "JS", "TypeScript": "TS", "Rust": "Rs", "Java": "Jv",
             "CSS": "CSS", "HTML": "HT", "Shell": "Sh", "Go": "Go", "C++": "C++", "C": "C", "Kotlin": "Kt"}


def _shade(hex_color, f):
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    if f >= 0:
        r, g, b = (round(v + (255 - v) * f) for v in (r, g, b))
    else:
        r, g, b = (round(v * (1 + f)) for v in (r, g, b))
    return f"#{r:02x}{g:02x}{b:02x}"


def _lum(hex_color):
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return .2126 * r + .7152 * g + .0722 * b


def solar_svg(d):
    """You are the sun; languages orbit as planets, repos as moons, recent pushes as comets."""
    h = 520
    cx, cy = W / 2, 255
    rnd = random.Random(11)
    out = []

    # star field
    for _ in range(110):
        sx, sy = rnd.uniform(12, W - 12), rnd.uniform(12, h - 12)
        r = rnd.choice([.6, .8, 1, 1.2, 1.5])
        if rnd.random() < .35:
            out.append(f'<circle cx="{sx:.0f}" cy="{sy:.0f}" r="{r}" fill="#c9d1d9" opacity=".5">'
                       f'<animate attributeName="opacity" values=".12;.8;.12" dur="{rnd.uniform(2.5, 6):.1f}s" '
                       f'begin="{rnd.uniform(0, 4):.1f}s" repeatCount="indefinite"/></circle>')
        else:
            out.append(f'<circle cx="{sx:.0f}" cy="{sy:.0f}" r="{r}" fill="#c9d1d9" opacity="{rnd.uniform(.15, .45):.2f}"/>')

    # sun glow + avatar
    out.append(f"""
<defs>
  <radialGradient id="sun"><stop offset="0" stop-color="#ffd77a" stop-opacity=".55"/><stop offset=".45" stop-color="#e3a63b" stop-opacity=".18"/><stop offset="1" stop-color="#e3a63b" stop-opacity="0"/></radialGradient>
  <clipPath id="av"><circle cx="{cx}" cy="{cy}" r="46"/></clipPath>
  <linearGradient id="tail" gradientUnits="userSpaceOnUse" x1="-90" y1="0" x2="0" y2="0"><stop offset="0" stop-color="#c9d1d9" stop-opacity="0"/><stop offset="1" stop-color="#e6edf3" stop-opacity=".85"/></linearGradient>
</defs>""")
    orbit_rx = [140, 192, 244, 296, 348]
    for rx in orbit_rx:
        out.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{rx * .46:.0f}" fill="none" stroke="#8b949e" '
                   f'stroke-opacity=".28" stroke-dasharray="3 6"/>')
    out.append(f'<circle cx="{cx}" cy="{cy}" r="120" fill="url(#sun)">'
               f'<animate attributeName="r" values="112;126;112" dur="6s" repeatCount="indefinite"/></circle>'
               f'<circle cx="{cx}" cy="{cy}" r="51" fill="#f5c86b"/>'
               f'<image href="{d["avatar"]}" xlink:href="{d["avatar"]}" x="{cx - 46}" y="{cy - 46}" width="92" height="92" '
               f'clip-path="url(#av)" preserveAspectRatio="xMidYMid slice"/>')

    # planets
    moons_per_lang = {}
    for r in d["repo_nodes"]:
        if r["primaryLanguage"]:
            n = r["primaryLanguage"]["name"]
            moons_per_lang[n] = moons_per_lang.get(n, 0) + 1
    top = d["lang_shares"][:5]
    for i, ((name, pct, color), rx) in enumerate(zip(top, orbit_rx)):
        ry = rx * .46
        pr = 15 + min(pct, 50) / 50 * 17
        dur = 26 + i * 11
        phase = rnd.random()
        path = f"M{cx - rx},{cy} a{rx},{ry} 0 1,0 {2 * rx},0 a{rx},{ry} 0 1,0 {-2 * rx},0"
        gid = f"pl{i}"
        abbr = LANG_ABBR.get(name, name[:2])
        ink = "#0d1117" if _lum(color) > .55 else "#ffffff"
        moons = []
        for k in range(min(max(moons_per_lang.get(name, 1), 1), 3)):
            mr = pr + 7 + k * 5
            md = 4 + k * 1.7
            moons.append(f'<circle r="{2.6 - k * .4:.1f}" fill="#e6edf3"><animateMotion dur="{md:.1f}s" repeatCount="indefinite" '
                         f'begin="-{rnd.uniform(0, md):.1f}s" path="M{mr},0 a{mr},{mr} 0 1,1 {-2 * mr},0 a{mr},{mr} 0 1,1 {2 * mr},0"/></circle>')
        out.append(f"""
<defs><radialGradient id="{gid}" cx="35%" cy="30%" r="75%"><stop offset="0" stop-color="{_shade(color, .45)}"/><stop offset=".55" stop-color="{color}"/><stop offset="1" stop-color="{_shade(color, -.45)}"/></radialGradient></defs>
<g>
  <animateMotion dur="{dur}s" repeatCount="indefinite" begin="-{phase * dur:.1f}s" path="{path}"/>
  <circle r="{pr + 4:.1f}" fill="{color}" opacity=".18"/>
  <circle r="{pr:.1f}" fill="url(#{gid})"/>
  <text y="{pr * .3:.1f}" text-anchor="middle" class="s" font-size="{pr * .72:.1f}" font-weight="800" fill="{ink}" fill-opacity=".85">{esc(abbr)}</text>
  {"".join(moons)}
  <text y="{pr + 20:.1f}" text-anchor="middle" class="m" font-size="13" font-weight="600" fill="#e6edf3" stroke="#05070b" stroke-width="3" paint-order="stroke">{esc(name)} {pct:.0f}%</text>
</g>""")

    # comets: most recently pushed repos
    recent = sorted((r for r in d["repo_nodes"] if r["name"].lower() != LOGIN.lower()),
                    key=lambda r: r["pushedAt"], reverse=True)[:3]
    lanes = [(-80, 70, W + 80, 230), (-80, 150, W + 80, 330), (W + 80, 60, -80, 200)]
    cycle = 15
    for j, (r, (x1, y1, x2, y2)) in enumerate(zip(recent, lanes)):
        path = f"M{x1},{y1} L{x2},{y2}"
        begin = j * 5
        timing = f'dur="{cycle}s" repeatCount="indefinite" begin="{begin}s" keyPoints="0;1;1" keyTimes="0;.42;1" calcMode="linear"'
        fade = f'<animate attributeName="opacity" values="0;1;1;0;0" keyTimes="0;.04;.36;.42;1" dur="{cycle}s" begin="{begin}s" repeatCount="indefinite"/>'
        out.append(f"""
<g opacity="0">{fade}
  <g><animateMotion {timing} rotate="auto" path="{path}"/>
    <line x1="-90" y1="0" x2="0" y2="0" stroke="url(#tail)" stroke-width="2.2" stroke-linecap="round"/>
    <circle r="3.6" fill="#ffffff"/><circle r="7" fill="#ffffff" opacity=".18"/>
  </g>
  <g><animateMotion {timing} path="{path}"/>
    <text x="12" y="-10" class="m" font-size="13" fill="#c9d1d9">{esc(r["name"])}</text>
  </g>
</g>""")

    out.append(f'<text x="34" y="44" class="m" font-size="15" letter-spacing="2.2" fill="#e6edf3">'
               f'SOLAR SYSTEM · @{esc(d["login"].upper())}</text>')
    out.append(f'<text x="{W - 34}" y="{h - 26}" text-anchor="end" class="m" font-size="12.5" fill="#8b949e">'
               f'planets = languages · moons = repos · comets = recent pushes</text>')

    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{W}" height="{h}" viewBox="0 0 {W} {h}" role="img" aria-label="Solar system of {esc(d["name"])}">
<title>Solar system of {esc(d["name"])}: languages as planets, repos as moons, recent pushes as comets</title>
{STYLE}
<clipPath id="clip"><rect width="{W}" height="{h}" rx="18"/></clipPath>
<g clip-path="url(#clip)">
<rect width="{W}" height="{h}" fill="#05070b"/>
{"".join(out)}
</g>
<rect x=".75" y=".75" width="{W - 1.5}" height="{h - 1.5}" rx="18" fill="none" stroke="{EDGE}" stroke-width="1.5"/>
</svg>
"""


def ring(cx, cy, r, sw, segments, delay):
    """Donut of language shares; segments = [(fraction, color)]."""
    circ = 2 * math.pi * r
    out = [f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#1d2533" stroke-width="{sw}"/>']
    start = 0.0
    for frac, color in segments:
        length = max(circ * frac - (1.2 if len(segments) > 1 else 0), 0.8)
        out.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" stroke-width="{sw}" '
            f'stroke-dasharray="0 {circ:.1f}" transform="rotate({-90 + start * 360:.1f} {cx} {cy})">'
            f'<animate attributeName="stroke-dasharray" values="0 {circ:.1f};{length:.1f} {circ:.1f}" '
            f'begin="{delay:.2f}s" dur="1s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines=".2 .8 .2 1"/></circle>')
        start += frac
    return "".join(out)


def projects_svg(d):
    gap, ch, top = 16, 150, 96
    cw = (W - 2 * 44 - gap) / 2
    rows = (len(d["featured"]) + 1) // 2
    h = top + rows * ch + (rows - 1) * gap + 44
    body = [
        f'<text x="44" y="62" class="m fade" font-size="13" font-weight="700" letter-spacing="3" fill="{ACCENT}">PROJECTS.LIST</text>',
        f'<text x="200" y="62" class="m fade" font-size="12" fill="{MUTED}">./projects.sh --all</text>',
        f'<text x="{W - 44}" y="62" text-anchor="end" class="m fade" font-size="12" fill="{MUTED}">{len(d["featured"])} projects</text>',
        f'<line x1="42" y1="74" x2="{W - 42}" y2="74" stroke="{ACCENT}" stroke-opacity=".55" stroke-width="1.5"/>',
    ]
    for i, r in enumerate(d["featured"]):
        x = 44 + (i % 2) * (cw + gap)
        y = top + (i // 2) * (ch + gap)
        delay = .2 + i * .15
        lang = r["primaryLanguage"] or {"name": "Code", "color": MUTED}
        total = r["languages"]["totalSize"]
        segs = [(e["size"] / total, e["node"]["color"] or MUTED) for e in r["languages"]["edges"]] if total else [(1, lang["color"])]
        pct = round(segs[0][0] * 100)
        title = clip(r["name"], 16, cw - 120, mono=True)
        cursor_x = x + 22 + text_w(title, 16, mono=True) + 8
        desc = wrap(r["description"] or FALLBACK_DESC, 11.5, cw - 120, 2, mono=True)
        pill_w = text_w(lang["name"], 10.5, mono=True) + 20
        rx, ry = x + cw - 52, y + 94
        body.append(
            f'<g class="fade" style="animation-delay:{delay:.2f}s">'
            f'<rect x="{x}" y="{y}" width="{cw}" height="{ch}" rx="12" fill="{PANEL}" fill-opacity=".9" stroke="{INNER}"/>'
            f'<text x="{x + 20}" y="{y + 21}" class="m" font-size="11" fill="{MUTED}"><tspan fill="{ACCENT}">•</tspan>  {esc(clip(r["name"], 11, cw - 70, mono=True))}</text>'
            f'<circle cx="{x + cw - 20}" cy="{y + 17}" r="4" fill="{MUTED}" fill-opacity=".7"/>'
            f'<line x1="{x}" y1="{y + 32}" x2="{x + cw}" y2="{y + 32}" stroke="{INNER}" stroke-opacity=".8"/>'
            f'<text x="{x + 22}" y="{y + 60}" class="m" font-size="16" font-weight="700" fill="{TEXT}">{esc(title)}</text>'
            f'<rect x="{cursor_x:.1f}" y="{y + 61}" width="10" height="2" fill="{ACCENT}" class="blink"/>'
            + "".join(f'<text x="{x + 22}" y="{y + 82 + j * 17}" class="m" font-size="11.5" fill="{MUTED}">{esc(t)}</text>'
                      for j, t in enumerate(desc))
            + f'<rect x="{x + 22}" y="{y + 107}" width="{pill_w:.0f}" height="18" rx="9" fill="{ACCENT}" fill-opacity=".1" stroke="{ACCENT}" stroke-opacity=".55"/>'
            f'<text x="{x + 22 + pill_w / 2:.1f}" y="{y + 120}" text-anchor="middle" class="m" font-size="10.5" fill="{ACCENT}">{esc(lang["name"])}</text>'
            f'<text x="{x + 22}" y="{y + ch - 9}" class="m" font-size="11" fill="{MUTED}"><tspan fill="#e3b341">★</tspan> {r["stargazerCount"]}<tspan dx="16">updated {ago(r["pushedAt"])}</tspan></text>'
            + ring(rx, ry, 22, 7, segs, delay + .3)
            + f'<text x="{rx}" y="{ry + 4}" text-anchor="middle" class="m" font-size="11" font-weight="700" fill="{TEXT}">{pct}%</text>'
            '</g>')
    return frame(h, "\n".join(body), f'{d["name"]} – projects')


SOCKET = "#1a2230"  # a day without contributions, or one already shot
SHIP = """<ellipse cx="0" cy="2" rx="30" ry="26" fill="url(#halo)"/>
  <path d="M-5.6 10 L-3.4 23 L-1.2 10 Z M1.2 10 L3.4 23 L5.6 10 Z" fill="url(#flame)">{flicker}</path>
  <path d="M-4 -5 L-19 8 L-19 13 L-5 10 Z M4 -5 L19 8 L19 13 L5 10 Z" fill="url(#wing)" stroke="#79c0ff" stroke-opacity=".55" stroke-width=".7"/>
  <path d="M-19 1 V14 M19 1 V14" stroke="#cae8ff" stroke-width="1.8" stroke-linecap="round"/>
  <path d="M0 -24 C3 -18 5 -10 5.2 -2 L6.4 11 L0 8.5 L-6.4 11 L-5.2 -2 C-5 -10 -3 -18 0 -24 Z" fill="url(#hull)" stroke="#cae8ff" stroke-opacity=".7" stroke-width=".8"/>
  <path d="M0 -14 C2 -11 2.6 -7 2.4 -3 L0 -1 L-2.4 -3 C-2.6 -7 -2 -11 0 -14 Z" fill="#0b2a55" stroke="#a5d6ff" stroke-width=".7"/>"""

SHOOTER_DEFS = f"""<style>
  .still{{display:none}} .boom text{{stroke:{BG};stroke-width:3;paint-order:stroke}}
  @media (prefers-reduced-motion:reduce){{.live{{display:none}}.still{{display:inline}}}}
</style>
<defs>
  <linearGradient id="hull" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e6f3ff"/><stop offset=".5" stop-color="{ACCENT}"/><stop offset="1" stop-color="#1f4fb5"/></linearGradient>
  <linearGradient id="wing" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#388bfd"/><stop offset="1" stop-color="#15315f"/></linearGradient>
  <linearGradient id="flame" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffdf9e"/><stop offset=".45" stop-color="#f0883e"/><stop offset="1" stop-color="#f0883e" stop-opacity="0"/></linearGradient>
  <linearGradient id="bolt" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset=".35" stop-color="#79c0ff"/><stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/></linearGradient>
  <linearGradient id="aim" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{ACCENT}" stop-opacity="0"/><stop offset="1" stop-color="{ACCENT}" stop-opacity=".5"/></linearGradient>
  <radialGradient id="flash"><stop offset="0" stop-color="#ffffff"/><stop offset=".35" stop-color="#a5d6ff" stop-opacity=".8"/><stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/></radialGradient>
  <radialGradient id="halo"><stop offset="0" stop-color="{ACCENT}" stop-opacity=".35"/><stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/></radialGradient>
</defs>"""


def _plural(n, word):
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def shooter_svg(d):
    weeks, total = d["weeks"], d["contributions"]
    left, right = 44, W - 44
    pitch, cell = 13.6, 10.8
    gx = right - (len(weeks) - 1) * pitch - cell
    gy = 108
    ship_y = gy + 7 * pitch + 42
    rail_y = ship_y + 32
    foot_y = rail_y + 24
    h = foot_y + 38
    nose_y = ship_y - 24

    days = [dd for wk in weeks for dd in wk["contributionDays"]]
    counts = sorted(dd["contributionCount"] for dd in days if dd["contributionCount"])
    q = [counts[int(len(counts) * f)] for f in (.25, .5, .75)] if counts else [1, 2, 3]

    def level(c):
        return sum(c > t for t in q)

    def cx_of(col):
        return gx + col * pitch + cell / 2

    by_col = {}
    for col, wk in enumerate(weeks):
        for dd in wk["contributionDays"]:
            if dd["contributionCount"]:
                row = (dt.date.fromisoformat(dd["date"]).weekday() + 1) % 7
                by_col.setdefault(col, {})[row] = dd["contributionCount"]

    # ---- schedule: ship sweeps left→right, shooting each column bottom-up.
    # Busy years fire faster so the loop never drags on.
    pace = max(.08, min(.3, 24 / max(len(counts), 1)))
    t, shots, score = .8, [], 0
    prev = min(by_col, default=0)
    frames, tilt = [(0.0, cx_of(prev))], [(0.0, 0)]
    rail = [(0.0, 0.0)]
    for col in sorted(by_col):
        if col != prev:
            move = max(.14, (col - prev) * .045)
            frames.append((t, cx_of(prev)))
            tilt += [(t, 0), (t + move / 2, min(5 + (col - prev) * 2, 16)), (t + move, 0)]
            t += move
            frames.append((t, cx_of(col)))
        for row in sorted(by_col[col], reverse=True):
            travel = min(.08 + (nose_y - gy - row * pitch) / 900, pace * .9)
            score += by_col[col][row]
            shots.append((col, row, by_col[col][row], t, t + travel, score))
            rail += [(t + travel, rail[-1][1]), (t + travel + .06, score / max(total, 1))]
            t += pace
        prev = col
    # ---- finale: banner, then the ship flies home and the grid refills behind it
    cleared = t + .3
    home = cleared + 1.7
    back = 1.5
    T = home + back + .5
    frames += [(home, cx_of(prev)), (home + back, frames[0][1]), (T, frames[0][1])]
    tilt += [(home, 0), (home + back * .3, -16), (home + back * .75, -10), (home + back, 0), (T, 0)]
    rail += [(home, rail[-1][1]), (home + back, 0), (T, 0)]

    def refill(col):
        """When the ship, eased by cubic-bezier(.4,0,.3,1), passes this column on its way home."""
        goal = (cx_of(prev) - cx_of(col)) / max(cx_of(prev) - frames[0][1], 1)
        us = [i / 200 for i in range(201)]
        u = next((u for u in us if 3 * (1 - u) * u * u + u ** 3 >= goal), 1)
        return home + back * (1.2 * (1 - u) ** 2 * u + .9 * (1 - u) * u * u + u ** 3)

    def kt(*times):
        vals, last = [], 0.0
        for tm in times:
            last = max(min(tm / T, 1.0), last)
            vals.append(f"{last:.4f}".rstrip("0").rstrip(".") or "0")
        return ";".join(vals)

    loop = f'dur="{T:.2f}s" repeatCount="indefinite"'

    def track(what, points, fmt=str, mode=""):
        """Animate an attribute (or a translate/rotate) through [(time, value)] points."""
        tag = (f'animateTransform attributeName="transform" type="{what}"' if what in ("translate", "rotate")
               else f'animate attributeName="{what}"')
        extra = {"": "", "step": 'calcMode="discrete" ',
                 "ease": f'calcMode="spline" keySplines="{";".join([".4 0 .3 1"] * (len(points) - 1))}" '}[mode]
        return (f'<{tag} values="{";".join(fmt(v) for _, v in points)}" '
                f'keyTimes="{kt(*[tm for tm, _ in points])}" {extra}{loop}/>')

    def xy(p):
        return f"{p[0]:.1f},{p[1]:.1f}"

    body = [SHOOTER_DEFS]

    # ---- header, same grammar as PROJECTS.LIST; the score counts along with the hits
    digits = len(str(total))
    dw, sx = 9.6, right - text_w(f"/{total}", 12, mono=True) - 4
    body.append(
        f'<text x="{left}" y="62" class="m fade" font-size="13" font-weight="700" letter-spacing="3" fill="{ACCENT}">CONTRIB.SHOOTER</text>'
        f'<text x="222" y="62" class="m fade" font-size="12" fill="{MUTED}">./shoot.sh --last-year</text>'
        f'<text x="{right}" y="62" text-anchor="end" class="m fade" font-size="12" fill="{MUTED}">/{total}</text>'
        f'<text x="{sx - digits * dw - 8:.1f}" y="62" text-anchor="end" class="m fade" font-size="11" letter-spacing="1.5" fill="{MUTED}">SCORE</text>'
        f'<line x1="42" y1="74" x2="{W - 42}" y2="74" stroke="{ACCENT}" stroke-opacity=".55" stroke-width="1.5"/>'
        f'<clipPath id="reel"><rect x="{sx - digits * dw - 1:.1f}" y="48" width="{digits * dw + 2:.1f}" height="18"/></clipPath>')
    reels = []
    for p in range(digits):
        x = sx - (digits - p - .5) * dw
        points = [(0.0, 0)]
        for tm, sc in [(s[4], s[5]) for s in shots] + [(home + back * .5, 0)]:
            digit = sc // 10 ** (digits - p - 1) % 10
            if digit != points[-1][1]:
                points.append((tm, digit))
        strip = "".join(f'<tspan x="{x:.1f}" y="{62 + n * 20}">{n}</tspan>' for n in range(10))
        reels.append(f'<text>{strip}{track("translate", points, lambda v: f"0,{-20 * v}", "step") if len(points) > 1 else ""}</text>')
    face = f'class="m" font-size="15" font-weight="700" text-anchor="middle" fill="{STAT_COLORS[3]}"'
    body.append(f'<g class="live"><g clip-path="url(#reel)" {face}>{"".join(reels)}</g></g>'
                f'<g class="still"><text x="{sx - digits * dw / 2:.1f}" y="62" {face}>{total}</text></g>')

    # ---- a few stars in the flight lane
    rnd = random.Random(7)
    for _ in range(26):
        body.append(f'<circle cx="{rnd.uniform(left, right):.0f}" cy="{rnd.uniform(gy + 7 * pitch + 8, rail_y - 8):.0f}" r="{rnd.choice([.6, .8, 1.1])}" fill="#c9d8ea" opacity=".35">'
                    f'<animate attributeName="opacity" values=".12;.6;.12" dur="{rnd.uniform(2.5, 5):.1f}s" begin="-{rnd.uniform(0, 5):.1f}s" repeatCount="indefinite"/></circle>')

    # ---- axes: months above, weekdays on the left
    label = f'class="m" font-size="10" fill="{MUTED}"'
    starts = [(col, dt.date.fromisoformat(wk["contributionDays"][0]["date"])) for col, wk in enumerate(weeks)]
    marks = [(col, day) for i, (col, day) in enumerate(starts) if i == 0 or day.month != starts[i - 1][1].month]
    for i, (col, day) in enumerate(marks):
        nxt = marks[i + 1][0] if i + 1 < len(marks) else len(weeks)
        if nxt - col >= 2:
            body.append(f'<text x="{gx + col * pitch:.1f}" y="{gy - 9}" {label}>{day:%b}</text>')
    for row, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        body.append(f'<text x="{left}" y="{gy + row * pitch + cell - 2:.1f}" {label}>{name}</text>')

    # ---- grid: empty sockets first, contribution cells on top
    size = f'width="{cell}" height="{cell}" rx="2.6"'
    sockets, live, still, booms = [], [], [], []
    for col, wk in enumerate(weeks):
        for dd in wk["contributionDays"]:
            row = (dt.date.fromisoformat(dd["date"]).weekday() + 1) % 7
            n = dd["contributionCount"]
            sockets.append(f'<rect x="{gx + col * pitch:.1f}" y="{gy + row * pitch:.1f}" {size}><title>{dd["date"]}: {_plural(n, "contribution")}</title></rect>')
    for i, (col, row, n, _, hit, _) in enumerate(shots):
        x, y, lv = gx + col * pitch, gy + row * pitch, level(n)
        c = GRID_GREEN[lv]
        rect = f'<rect x="{x:.1f}" y="{y:.1f}" {size} fill="{c}"'
        still.append(rect + "/>")
        again = refill(col)
        live.append(rect + '><animate attributeName="fill" calcMode="discrete" '
                    f'values="{c};#eafff0;{SOCKET};#b6f5c2;{c}" keyTimes="{kt(0, hit, hit + .09, again, again + .12)}" {loop}/></rect>')
        r = 9 + lv * 2.5  # bigger days, bigger bang
        drift = 15 if i % 2 else -15  # neighbours part ways, so their numbers stay readable
        rays = " ".join(f"M{math.cos(a) * r * .5:.1f} {math.sin(a) * r * .5:.1f}L{math.cos(a) * r:.1f} {math.sin(a) * r:.1f}"
                        for a in (math.pi * (k / 4 + .125) for k in range(8)))
        booms.append(
            f'<g class="boom" transform="translate({x + cell / 2:.1f},{y + cell / 2:.1f})" opacity="0">'
            f'<animate attributeName="opacity" values="0;0;1;1;0;0" keyTimes="{kt(0, hit, hit + .02, hit + .3, hit + .75, T)}" {loop}/>'
            f'<path d="{rays}"><animateTransform attributeName="transform" type="scale" values=".3;.3;1.15;1.15" keyTimes="{kt(0, hit, hit + .5, T)}" {loop}/></path>'
            f'<text y="3">+{n}<animate attributeName="x" values="0;0;{drift};{drift}" keyTimes="{kt(0, hit, hit + .75, T)}" {loop}/></text></g>')
    body.append(f'<g fill="{SOCKET}" stroke="#2a3649" stroke-width=".6">{"".join(sockets)}</g>')
    body.append(f'<g class="live">{"".join(live)}</g><g class="still">{"".join(still)}</g>')

    # ---- progress rail + footer
    rw = right - left
    body.append(f'<rect x="{left}" y="{rail_y}" width="{rw}" height="2" rx="1" fill="{INNER}" fill-opacity=".6"/>')
    if shots:
        body.append(f'<g class="live"><rect x="{left}" y="{rail_y}" width="0" height="2" rx="1" fill="{GRID_GREEN[3]}">'
                    f'{track("width", rail, lambda v: f"{rw * v:.0f}")}</rect></g>')
    best = max(days, key=lambda dd: dd["contributionCount"], default=None)
    streak = run = 0
    for dd in days:
        run = run + 1 if dd["contributionCount"] else 0
        streak = max(streak, run)
    facts = [("active days", str(len(counts))), ("longest streak", _plural(streak, "day"))]
    if counts:
        day = dt.date.fromisoformat(best["date"])
        facts.insert(0, ("best day", f'{best["contributionCount"]} on {day:%b} {day.day}'))
    spans = "".join(f'<tspan dx="{22 if i else 0}">{k} </tspan><tspan fill="{TEXT}" font-weight="700">{v}</tspan>'
                    for i, (k, v) in enumerate(facts))
    body.append(f'<text x="{left}" y="{foot_y}" class="m" font-size="11" fill="{MUTED}">{spans}</text>')
    lx = right - 28 - 5 * 13.6
    body.append(f'<text x="{lx - 6:.1f}" y="{foot_y}" text-anchor="end" {label}>Less</text>'
                + "".join(f'<rect x="{lx + i * 13.6:.1f}" y="{foot_y - 9}" {size} fill="{c}"/>' for i, c in enumerate([SOCKET] + GRID_GREEN))
                + f'<text x="{right}" y="{foot_y}" text-anchor="end" {label}>More</text>')

    # ---- the action: one bolt is enough, shots never overlap
    ship_x = frames[0][1]
    if shots:
        fly, on, flash = [(0.0, (ship_x, nose_y))], [(0.0, 0)], [(0.0, 0)]
        for col, row, _, fire, hit, _ in shots:
            fly += [(fire, (cx_of(col), nose_y - 6)), (hit, (cx_of(col), gy + row * pitch + cell / 2))]
            on += [(fire, 1), (hit, 0)]
            flash += [(fire, .9), (fire + min(.07, pace / 2), 0)]
        fly.append((T, fly[-1][1]))
        body.append('<g class="live">'
                    f'<g opacity="0">{track("opacity", on, mode="step")}'
                    f'<rect x="-1.3" y="0" width="2.6" height="15" rx="1.3" fill="url(#bolt)">{track("translate", fly, xy)}</rect></g>'
                    f'<g fill="#d7ffe0" stroke="{GRID_GREEN[3]}" stroke-width="1.6" stroke-linecap="round" class="m" font-size="10" font-weight="700" text-anchor="middle">'
                    f'{"".join(booms)}</g></g>')
        flicker = ('<animate attributeName="d" values="M-5.6 10 L-3.4 23 L-1.2 10 Z M1.2 10 L3.4 23 L5.6 10 Z;M-5 10 L-3.4 17 L-1.8 10 Z M1.8 10 L3.4 17 L5 10 Z;'
                   'M-5.6 10 L-3.4 23 L-1.2 10 Z M1.2 10 L3.4 23 L5.6 10 Z" dur=".22s" repeatCount="indefinite"/>')
        body.append(
            f'<g class="live"><g transform="translate({ship_x:.1f},{ship_y:.1f})">'
            f'{track("translate", frames, lambda x: xy((x, ship_y)), "ease")}'
            f'<rect x="-.5" y="{gy - ship_y:.1f}" width="1" height="{nose_y - gy:.1f}" fill="url(#aim)"/>'
            f'<circle cy="-26" r="10" fill="url(#flash)" opacity="0">{track("opacity", flash, mode="step")}</circle>'
            f'<g>{track("rotate", tilt)}{SHIP.format(flicker=flicker)}</g></g></g>')
        bx, by = gx + ((len(weeks) - 1) * pitch + cell) / 2, gy + 3.5 * pitch - 1.4
        body.append(
            f'<g class="live"><g opacity="0"><animate attributeName="opacity" values="0;0;1;1;0;0" keyTimes="{kt(0, cleared, cleared + .2, home - .2, home, T)}" {loop}/>'
            f'<rect x="{bx - 118:.1f}" y="{by - 19:.1f}" width="236" height="38" rx="19" fill="{BG}" fill-opacity=".94" stroke="{GRID_GREEN[3]}" stroke-width="1.4"/>'
            f'<text x="{bx + 1.5:.1f}" y="{by + 5:.1f}" text-anchor="middle" class="m" font-size="14" font-weight="700" letter-spacing="3" fill="{GRID_GREEN[3]}">YEAR CLEARED</text></g></g>')
    body.append(f'<g class="{"still" if shots else ""}" transform="translate({W / 2},{ship_y:.1f})">{SHIP.format(flicker="")}</g>')
    return frame(round(h), "\n".join(body), f"{_plural(total, 'contribution')} in the last year")


def stats_svg(d):
    h = 222
    tiles = [("Stars", d["stars"]), ("Contributions", d["contributions"]),
             ("Repos", d["repos"]), ("Followers", d["followers"])]
    peak = max(v for _, v in tiles) or 1
    gap, x0, y0, th = 14, 40, 104, 90
    tw = (W - 2 * x0 - 3 * gap) / 4
    body = [
        f'<text x="44" y="66" class="s fade" font-size="26" font-weight="800" fill="{TEXT}">Profile Signal</text>',
        f'<text x="46" y="88" class="s fade" font-size="13" font-weight="600" letter-spacing="1" fill="{MUTED}" style="animation-delay:.1s">Live GitHub stats, refreshed daily</text>',
    ]
    for i, ((label, val), col) in enumerate(zip(tiles, STAT_COLORS)):
        x = x0 + i * (tw + gap)
        delay = .2 + i * .12
        bar = max((tw - 44) * val / peak, 10)
        body.append(
            f'<g class="fade" style="animation-delay:{delay:.2f}s">'
            f'<rect x="{x:.1f}" y="{y0}" width="{tw:.1f}" height="{th}" rx="14" fill="#0b1019" fill-opacity=".85" stroke="{INNER}"/>'
            f'<text x="{x + 22:.1f}" y="{y0 + 28}" class="s" font-size="13" font-weight="600" letter-spacing=".6" fill="{MUTED}">{label}</text>'
            f'<text x="{x + 22:.1f}" y="{y0 + 62}" class="s" font-size="32" font-weight="800" fill="{col}">{val}</text>'
            f'<rect x="{x + 22:.1f}" y="{y0 + 72}" width="{tw - 44:.1f}" height="6" rx="3" fill="#1d2330"/>'
            f'<rect x="{x + 22:.1f}" y="{y0 + 72}" width="{bar:.1f}" height="6" rx="3" fill="{col}" class="grow" style="animation-delay:{delay + .2:.2f}s"/>'
            '</g>')
    return frame(h, "\n".join(body), f'{d["name"]} – GitHub stats')


def _pill(px, h, icon, label, value):
    pw = max(text_w(value, 15, bold=True) + 80, 200)
    return pw, f"""
<g class="fade" style="animation-delay:.15s">
  <rect x="{px:.1f}" y="{h / 2 - 26}" width="{pw:.1f}" height="52" rx="26" fill="#0d1117" stroke="url(#rim)" stroke-width="1.6"/>
  {icon(px + 30, h / 2)}
  <text x="{px + 56:.1f}" y="{h / 2 - 4}" class="s" font-size="11" font-weight="600" letter-spacing=".6" fill="{MUTED}">{esc(label)}</text>
  <text x="{px + 56:.1f}" y="{h / 2 + 14}" class="s" font-size="15" font-weight="700" fill="{TEXT}">{esc(value)}</text>
</g>"""


def _github_icon(cx, cy):
    return (f'<circle cx="{cx:.1f}" cy="{cy}" r="15" fill="#21262d"/>'
            f'<path d="{OCTOCAT}" fill="{TEXT}" transform="translate({cx - 9:.1f},{cy - 9}) scale(1.125)"/>')


def _linkedin_icon(cx, cy):
    return (f'<circle cx="{cx:.1f}" cy="{cy}" r="15" fill="#0a66c2"/>'
            f'<text x="{cx:.1f}" y="{cy + 5.5}" text-anchor="middle" class="s" font-size="15" font-weight="800" fill="#ffffff">in</text>')


def social_svgs(d):
    """One card, split into two halves so each pill can carry its own link in the README."""
    h, seam, gap = 120, W / 2, 10
    handle = "@" + d["login"]
    gw, _ = _pill(0, h, _github_icon, "GitHub", handle)
    _, gh_pill = _pill(seam - gap - gw, h, _github_icon, "GitHub", handle)
    _, li_pill = _pill(seam + gap, h, _linkedin_icon, "LinkedIn", d["name"])
    rim = (f'<defs><linearGradient id="rim" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#e6edf3" stop-opacity=".7"/>'
           f'<stop offset=".5" stop-color="{ACCENT}" stop-opacity=".5"/><stop offset="1" stop-color="#e6edf3" stop-opacity=".6"/></linearGradient></defs>')
    full = frame(h, rim + gh_pill + li_pill, f"GitHub {handle} · LinkedIn {d['name']}")
    head = f'width="{W}" height="{h}" viewBox="0 0 {W} {h}"'
    assert head in full
    return {
        "social-github": full.replace(head, f'width="{seam:.0f}" height="{h}" viewBox="0 0 {seam:.0f} {h}"'),
        "social-linkedin": full.replace(head, f'width="{seam:.0f}" height="{h}" viewBox="{seam:.0f} 0 {seam:.0f} {h}"'),
    }


# ------------------------------------------------------------------ readme
def readme(d):
    gh = d["url"]
    img = './assets/profile/{}.svg'
    return f"""<!-- Generated by scripts/generate_profile.py – edit the script, not this file. -->
<div align="center">

<a href="{gh}"><img src="{img.format("solar")}" width="100%" alt="Solar system of {esc(d["name"])}: {esc(", ".join(f"{n} {p:.0f}%" for n, p, _ in d["lang_shares"][:5]))}"/></a>

<a href="{gh}?tab=repositories"><img src="{img.format("projects")}" width="100%" alt="Projects: {esc(", ".join(r["name"] for r in d["featured"]))}"/></a>

<img src="{img.format("shooter")}" width="100%" alt="{d["contributions"]} contributions in the last year, shot down by a tiny spaceship"/>

<img src="{img.format("stats")}" width="100%" alt="{d["stars"]} stars · {d["contributions"]} contributions · {d["repos"]} repos · {d["followers"]} followers"/>

<a href="{gh}"><img src="{img.format("social-github")}" width="50%" alt="GitHub @{d["login"]}"/></a><a href="{LINKEDIN}"><img src="{img.format("social-linkedin")}" width="50%" alt="LinkedIn {esc(d["name"])}"/></a>

</div>
"""


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--data":
        with open(sys.argv[2]) as fh:
            raw = json.load(fh)
        user = raw.get("data", {}).get("user", raw)
    else:
        user = fetch()
    d = summarize(user)
    os.makedirs(ASSETS, exist_ok=True)
    for name, fn in [("solar", solar_svg), ("projects", projects_svg), ("shooter", shooter_svg),
                     ("stats", stats_svg)]:
        with open(os.path.join(ASSETS, f"{name}.svg"), "w") as fh:
            fh.write(fn(d))
    for name, svg in social_svgs(d).items():
        with open(os.path.join(ASSETS, f"{name}.svg"), "w") as fh:
            fh.write(svg)
    with open(os.path.join(ROOT, "README.md"), "w") as fh:
        fh.write(readme(d))
    print(f"README + 5 cards · {d['repos']} repos · {d['contributions']} contributions")


if __name__ == "__main__":
    main()
