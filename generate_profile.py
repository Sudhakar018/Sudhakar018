import html
import json
import os
import urllib.request
from collections import Counter
from datetime import datetime, timezone

# ===== CONFIGURE YOUR LOCATION =====
CITY = "Chennai"
LAT = 13.0827
LON = 80.2707
# ===================================

USERNAME = os.environ.get("GITHUB_USERNAME", "octocat")
TOKEN = os.environ.get("GITHUB_TOKEN", "")

BOOK_PALETTE = [
    ("#b55d4c", "#f4e7d3"),  # terracotta
    ("#4f7363", "#f4e7d3"),  # sage
    ("#c99242", "#261b12"),  # ochre
    ("#4d627a", "#f4e7d3"),  # slate blue
    ("#7d5a73", "#f4e7d3"),  # muted plum
]

LANG_SHORT = {
    "Python": "PY",
    "JavaScript": "JS",
    "TypeScript": "TS",
    "Java": "JAVA",
    "Kotlin": "KT",
    "C++": "C++",
    "C": "C",
    "C#": "C#",
    "Go": "GO",
    "Rust": "RS",
    "HTML": "HTML",
    "CSS": "CSS",
    "Shell": "SH",
    "SQL": "SQL",
    "PLpgSQL": "SQL",
    "Dart": "DART",
    "R": "R",
}


def fmt_num(n):
    if n >= 1000:
        return f"{n / 1000:.1f}K"
    return str(n)


def fetch_json(url, payload=None, github=False):
    headers = {"User-Agent": "vinland-github-profile"}
    data = None
    if github and TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get_weather():
    url = (
        f"https://api.open-meteo.com/v1/forecast"
        f"?latitude={LAT}&longitude={LON}"
        f"&current=temperature_2m,weather_code,is_day&timezone=auto"
    )
    try:
        cur = fetch_json(url)["current"]
        return (
            round(cur.get("temperature_2m", 26)),
            int(cur.get("weather_code", 0)),
            int(cur.get("is_day", 1)) == 1,
        )
    except Exception:
        return 26, 0, True


def get_github_data():
    stats = {"commits": 0, "prs": 0, "stars": 0, "streak": 0}
    commits = []
    langs = Counter()
    fallback_repos = []

    # 1. GraphQL query for accurate commits, PRs, stars, streak, and languages
    if TOKEN:
        query = """
        query($login: String!) {
          user(login: $login) {
            contributionsCollection {
              totalCommitContributions
              contributionCalendar {
                weeks {
                  contributionDays {
                    contributionCount
                  }
                }
              }
            }
            pullRequests { totalCount }
            repositories(first: 100, ownerAffiliations: OWNER, isFork: false, orderBy: {field: PUSHED_AT, direction: DESC}) {
              nodes {
                name
                stargazerCount
                pushedAt
                primaryLanguage { name }
              }
            }
          }
        }
        """
        try:
            res = fetch_json(
                "https://api.github.com/graphql",
                payload={"query": query, "variables": {"login": USERNAME}},
                github=True,
            )
            user = res.get("data", {}).get("user") or {}
            cc = user.get("contributionsCollection") or {}
            stats["commits"] = cc.get("totalCommitContributions", 0)
            stats["prs"] = (user.get("pullRequests") or {}).get("totalCount", 0)

            best = cur = 0
            for week in (cc.get("contributionCalendar") or {}).get("weeks", []):
                for day in week.get("contributionDays", []):
                    if day.get("contributionCount", 0) > 0:
                        cur += 1
                        if cur > best:
                            best = cur
                    else:
                        cur = 0
            stats["streak"] = best

            for r in (user.get("repositories") or {}).get("nodes", []):
                stats["stars"] += r.get("stargazerCount", 0)
                lang = (r.get("primaryLanguage") or {}).get("name")
                if lang:
                    langs[lang] += 1
                fallback_repos.append((r.get("name", "repo"), (r.get("pushedAt") or "")[:10]))
        except Exception:
            pass

    # 2. REST fallback if running locally without GITHUB_TOKEN
    if not fallback_repos:
        try:
            repos = fetch_json(
                f"https://api.github.com/users/{USERNAME}/repos?per_page=100&sort=pushed",
                github=True,
            )
            for r in repos:
                stats["stars"] += r.get("stargazers_count", 0)
                if r.get("language"):
                    langs[r["language"]] += 1
                fallback_repos.append((r.get("name", "repo"), (r.get("pushed_at") or "")[:10]))
        except Exception:
            pass

    # 3. Recent public commit messages for the laptop terminal
    try:
        events = fetch_json(
            f"https://api.github.com/users/{USERNAME}/events/public?per_page=30",
            github=True,
        )
        for ev in events:
            if ev.get("type") == "PushEvent":
                for c in ev.get("payload", {}).get("commits", []):
                    sha = c.get("sha", "")[:7]
                    msg = (c.get("message") or "").splitlines()[0].strip()
                    if sha and msg:
                        commits.append((sha, msg))
                    if len(commits) >= 4:
                        break
            if len(commits) >= 4:
                break
    except Exception:
        pass

    if len(commits) < 4:
        for name, pushed in fallback_repos:
            if len(commits) >= 4:
                break
            commits.append(("repo", f"updated {name} ({pushed})"))

    top_langs = [l for l, _ in langs.most_common(5)] or ["Java", "Python", "SQL", "JS", "HTML"]
    return stats, commits[:4], top_langs


def sky_and_weather(code, is_day):
    if code in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82, 95, 96, 99):
        label = "STORM" if code >= 95 else "RAIN"
        sky_top, sky_bot = ("#556878", "#8d9ea8") if is_day else ("#121d2b", "#293b4f")
        fx = """
        <g fill="#d9e2e8" opacity="0.65" class="drift">
          <ellipse cx="145" cy="64" rx="46" ry="15"/>
          <ellipse cx="180" cy="60" rx="34" ry="14"/>
          <ellipse cx="345" cy="70" rx="52" ry="16"/>
          <ellipse cx="388" cy="66" rx="34" ry="13"/>
        </g>
        <g stroke="#b8d4e8" stroke-width="1.4" opacity="0.65">
          <line class="rain r1" x1="110" y1="68" x2="102" y2="92"/>
          <line class="rain r2" x1="175" y1="64" x2="167" y2="88"/>
          <line class="rain r3" x1="250" y1="72" x2="242" y2="96"/>
          <line class="rain r1" x1="330" y1="66" x2="322" y2="90"/>
          <line class="rain r2" x1="410" y1="70" x2="402" y2="94"/>
          <line class="rain r3" x1="465" y1="64" x2="457" y2="88"/>
        </g>"""
    elif code in (1, 2, 3, 45, 48):
        label = "MIST" if code in (45, 48) else "SOFT CLOUDS"
        sky_top, sky_bot = ("#7a9bb0", "#d8dfd6") if is_day else ("#162233", "#31465c")
        fx = """
        <g fill="#f5f1e6" opacity="0.72" class="drift">
          <ellipse cx="150" cy="72" rx="48" ry="15"/>
          <ellipse cx="185" cy="66" rx="34" ry="14"/>
          <ellipse cx="335" cy="62" rx="56" ry="16"/>
          <ellipse cx="378" cy="58" rx="36" ry="13"/>
        </g>"""
    else:
        label = "GENTLE BREEZE" if is_day else "CLEAR NIGHT"
        if is_day:
            sky_top, sky_bot = "#7fb2c9", "#f4dfb3"
            fx = """
            <!-- Warm sunbeams -->
            <polygon points="85,26 195,26 320,252 170,252" fill="#fff4d1" opacity="0.16"/>
            <polygon points="165,26 235,26 395,252 295,252" fill="#fff4d1" opacity="0.10"/>
            <!-- Soft clouds -->
            <g fill="#fffaf0" opacity="0.82" class="drift">
              <ellipse cx="148" cy="66" rx="42" ry="13"/>
              <ellipse cx="176" cy="61" rx="28" ry="12"/>
              <ellipse cx="355" cy="56" rx="48" ry="14"/>
              <ellipse cx="390" cy="52" rx="30" ry="11"/>
            </g>
            <!-- Distant birds -->
            <g fill="none" stroke="#4f605e" stroke-width="1.4" stroke-linecap="round" opacity="0.65">
              <path d="M235 58 q4 -4 8 0 q4 -4 8 0"/>
              <path d="M262 72 q3 -3 6 0 q3 -3 6 0"/>
            </g>"""
        else:
            sky_top, sky_bot = "#101b2e", "#283e59"
            fx = """
            <!-- Crescent moon -->
            <circle cx="140" cy="68" r="16" fill="#f7eab5"/>
            <circle cx="147" cy="64" r="14" fill="#16253b"/>
            <!-- Twinkling stars -->
            <g fill="#fff6d6">
              <circle class="twinkle t1" cx="92" cy="52" r="1.6"/>
              <circle class="twinkle t2" cx="215" cy="48" r="1.8"/>
              <circle class="twinkle t1" cx="288" cy="66" r="1.5"/>
              <circle class="twinkle t2" cx="364" cy="46" r="1.8"/>
              <circle class="twinkle t1" cx="430" cy="70" r="1.5"/>
            </g>"""

    night_tint = "" if is_day else '<rect x="44" y="110" width="516" height="145" fill="#0d1829" opacity="0.46"/>'
    return label, sky_top, sky_bot, fx, night_tint


def build_books(top_langs):
    parts = []
    x = 696
    heights = [46, 40, 48, 42, 44]
    for i, lang in enumerate(top_langs[:5]):
        bg, fg = BOOK_PALETTE[i % len(BOOK_PALETTE)]
        short = LANG_SHORT.get(lang, lang[:4].upper())
        h = heights[i % len(heights)]
        y = 122 - h
        w = 24
        parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2" fill="{bg}" stroke="#261a12" stroke-width="1"/>'
            f'<line x1="{x + 3}" y1="{y + 6}" x2="{x + w - 3}" y2="{y + 6}" stroke="{fg}" stroke-opacity="0.45" stroke-width="1.2"/>'
            f'<text x="{x + w / 2}" y="{y + h / 2 + 4}" text-anchor="middle" fill="{fg}" '
            f'font-size="7.5" font-weight="bold" font-family="monospace">{html.escape(short)}</text>'
        )
        x += w + 3
    return "\n".join(parts)


def build_commits(commits):
    lines = []
    y = 224
    for sha, msg in commits:
        short_msg = msg[:28] + ("…" if len(msg) > 28 else "")
        lines.append(
            f'<text x="252" y="{y}" font-size="9.2" font-family="monospace">'
            f'<tspan fill="#d9a75a">{html.escape(sha)}</tspan> '
            f'<tspan fill="#d9d3c7">{html.escape(short_msg)}</tspan></text>'
        )
        y += 14
    return "\n".join(lines)


def build_wheat_stalks():
    stalks = []
    positions = [65, 82, 102, 124, 146, 168, 192, 214, 236, 488, 508, 528, 544]
    for i, x in enumerate(positions):
        cls = "sway1" if i % 2 == 0 else "sway2"
        h = 26 + (i % 3) * 7
        y_top = 252 - h
        stalks.append(
            f'<g class="{cls}" style="transform-origin: {x}px 252px;">'
            f'<path d="M{x} 252 Q{x - 3} {y_top + 12} {x + 4} {y_top}" stroke="#c28e34" stroke-width="1.6" fill="none"/>'
            f'<ellipse cx="{x + 5}" cy="{y_top}" rx="2.4" ry="5.5" transform="rotate(14 {x + 5} {y_top})" fill="#ebc367"/>'
            f'</g>'
        )
    return "\n".join(stalks)


def generate_valley_svg(temp, code, is_day, commits, top_langs):
    label, sky_top, sky_bot, fx, night_tint = sky_and_weather(code, is_day)
    books_svg = build_books(top_langs)
    commits_svg = build_commits(commits)
    wheat_svg = build_wheat_stalks()
    weather_text = html.escape(f"{CITY.upper()} • {temp}°C • {label}")
    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 380" width="900" height="380">
  <defs>
    <clipPath id="valley-win">
      <rect x="44" y="26" width="516" height="226" rx="2"/>
    </clipPath>
    <linearGradient id="skyGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{sky_top}"/>
      <stop offset="100%" stop-color="{sky_bot}"/>
    </linearGradient>
    <linearGradient id="wallGrad" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#4e3627"/>
      <stop offset="100%" stop-color="#312117"/>
    </linearGradient>
    <linearGradient id="deskGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#7c563b"/>
      <stop offset="45%" stop-color="#61412b"/>
      <stop offset="100%" stop-color="#472f1f"/>
    </linearGradient>
    <linearGradient id="wheatGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#e8c066"/>
      <stop offset="100%" stop-color="#c48f37"/>
    </linearGradient>
  </defs>

  <style>
    @keyframes sway {{ 0%, 100% {{ transform: rotate(-2.5deg); }} 50% {{ transform: rotate(3deg); }} }}
    @keyframes drift {{ 0%, 100% {{ transform: translateX(0px); }} 50% {{ transform: translateX(14px); }} }}
    @keyframes steam {{
      0% {{ transform: translateY(0px); opacity: 0; }}
      35% {{ opacity: 0.65; }}
      100% {{ transform: translateY(-16px); opacity: 0; }}
    }}
    @keyframes floatZ {{
      0% {{ transform: translate(0px, 0px); opacity: 0; }}
      35% {{ opacity: 0.9; }}
      100% {{ transform: translate(8px, -22px); opacity: 0; }}
    }}
    @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
    @keyframes rainFall {{
      0% {{ transform: translate(0px, -14px); opacity: 0; }}
      25% {{ opacity: 0.7; }}
      100% {{ transform: translate(-18px, 165px); opacity: 0; }}
    }}
    @keyframes twinkle {{ 0%, 100% {{ opacity: 0.25; }} 50% {{ opacity: 1; }} }}
    .sway1 {{ animation: sway 4.2s ease-in-out infinite; }}
    .sway2 {{ animation: sway 5.1s ease-in-out 0.8s infinite; }}
    .drift {{ animation: drift 12s ease-in-out infinite; }}
    .s1 {{ animation: steam 3s ease-out infinite; }}
    .s2 {{ animation: steam 3s ease-out 1.4s infinite; }}
    .z1 {{ animation: floatZ 3.6s ease-out infinite; }}
    .z2 {{ animation: floatZ 3.6s ease-out 1.2s infinite; }}
    .z3 {{ animation: floatZ 3.6s ease-out 2.4s infinite; }}
    .cursor {{ animation: blink 1.1s infinite; }}
    .rain {{ animation: rainFall 1.3s linear infinite; }}
    .r2 {{ animation-delay: 0.45s; }}
    .r3 {{ animation-delay: 0.9s; }}
    .twinkle {{ animation: twinkle 2.8s infinite; }}
    .t2 {{ animation-delay: 1.4s; }}
  </style>

  <!-- Outer Rounded Frame & Wooden Cabin Wall -->
  <rect x="0.5" y="0.5" width="899" height="379" rx="14" fill="url(#wallGrad)" stroke="#30363d"/>
  <!-- Vertical Cabin Plank Seams -->
  <g stroke="#24170f" stroke-width="1.2" opacity="0.55">
    <line x1="22" y1="1" x2="22" y2="379"/>
    <line x1="600" y1="1" x2="600" y2="379"/>
    <line x1="668" y1="1" x2="668" y2="379"/>
    <line x1="744" y1="1" x2="744" y2="379"/>
    <line x1="822" y1="1" x2="822" y2="379"/>
  </g>

  <!-- Window Outer Wood Casing -->
  <rect x="34" y="16" width="536" height="244" rx="4" fill="#6b4931" stroke="#24170f" stroke-width="2"/>
  <rect x="40" y="22" width="524" height="232" rx="2" fill="#3a2619"/>

  <!-- Peaceful Valley Landscape inside Window -->
  <g clip-path="url(#valley-win)">
    <rect x="44" y="26" width="516" height="226" fill="url(#skyGrad)"/>
    {fx}

    <!-- Distant Blue-Green Mountain Ridge -->
    <path d="M44 156 Q130 120 230 144 T420 132 T560 152 L560 252 L44 252 Z" fill="#6e8c7f"/>
    <!-- Mid Rolling Green Hills -->
    <path d="M44 172 Q165 142 290 166 T560 148 L560 252 L44 252 Z" fill="#668a5c"/>
    <path d="M44 192 Q210 174 360 162 T560 174 L560 252 L44 252 Z" fill="#82a35c"/>

    <!-- Winding Dirt Path -->
    <path d="M350 252 Q368 214 398 196 Q418 184 405 166" fill="none" stroke="#d9c398" stroke-width="10" stroke-linecap="round" opacity="0.85"/>
    <path d="M350 252 Q368 214 398 196 Q418 184 405 166" fill="none" stroke="#c2a778" stroke-width="4" stroke-linecap="round" opacity="0.6"/>

    <!-- Lone Vinland Oak Tree on the Hill -->
    <g transform="translate(396, 114)">
      <path d="M16 54 L19 30 L25 30 L28 54 Z" fill="#593c28"/>
      <ellipse cx="22" cy="24" rx="26" ry="18" fill="#4f7545"/>
      <ellipse cx="10" cy="28" rx="15" ry="12" fill="#5e8750"/>
      <ellipse cx="34" cy="27" rx="15" ry="12" fill="#44663c"/>
      <ellipse cx="22" cy="14" rx="18" ry="12" fill="#6f9959"/>
    </g>

    <!-- Distant Grazing Sheep -->
    <g fill="#f7f3e8">
      <ellipse cx="332" cy="177" rx="5.5" ry="3.5"/>
      <circle cx="327" cy="176" r="2" fill="#403831"/>
      <ellipse cx="352" cy="182" rx="5" ry="3.2"/>
      <circle cx="357" cy="181" r="1.8" fill="#403831"/>
    </g>

    <!-- Golden Wheat Field Foreground -->
    <path d="M44 198 Q185 186 335 212 Q450 226 560 202 L560 252 L44 252 Z" fill="url(#wheatGrad)"/>
    <path d="M44 218 Q170 208 310 232 Q440 242 560 220 L560 252 L44 252 Z" fill="#d49f42" opacity="0.8"/>
    {wheat_svg}

    {night_tint}

    <!-- Swung-Open Wooden Casement Window Frame (Right Side) -->
    <g transform="translate(494, 30)">
      <polygon points="0,12 58,0 58,216 0,204" fill="#7a5337" stroke="#2e1d13" stroke-width="2"/>
      <polygon points="8,20 50,11 50,104 8,108" fill="#ffffff" fill-opacity="0.16" stroke="#472f1e" stroke-width="1.5"/>
      <polygon points="8,116 50,112 50,203 8,195" fill="#ffffff" fill-opacity="0.14" stroke="#472f1e" stroke-width="1.5"/>
    </g>

    <!-- Planter Box with Green Sprouts on Left Sill -->
    <g transform="translate(64, 224)">
      <rect x="0" y="10" width="76" height="18" rx="2" fill="#825738" stroke="#362215" stroke-width="1.4"/>
      <rect x="4" y="10" width="68" height="4" fill="#4a3220"/>
      <g fill="#7fb05b" stroke="#3d5e2b" stroke-width="0.8">
        <path d="M16 10 L16 2 M16 5 Q10 1 11 6 M16 5 Q22 1 21 6"/>
        <path d="M38 10 L38 0 M38 4 Q31 -1 33 5 M38 4 Q45 -1 43 5"/>
        <path d="M60 10 L60 2 M60 5 Q54 1 55 6 M60 5 Q66 1 65 6"/>
      </g>
    </g>
  </g>

  <!-- Window Sill & Live Weather Wooden Plaque -->
  <rect x="28" y="252" width="548" height="12" rx="2" fill="#7c563b" stroke="#261910" stroke-width="1.5"/>
  <rect x="44" y="268" width="186" height="22" rx="4" fill="#2b1e15" stroke="#8a6244" stroke-width="1.2"/>
  <text x="137" y="282.5" text-anchor="middle" fill="#eddab7" font-size="9.5" font-weight="bold" font-family="monospace">{weather_text}</text>

  <!-- Right Cabin Wall: Hanging Dried Herbs -->
  <g transform="translate(604, 88)">
    <rect x="-8" y="0" width="62" height="8" rx="2" fill="#6b4931" stroke="#261910" stroke-width="1"/>
    <circle cx="10" cy="4" r="2.2" fill="#3b2619"/>
    <circle cx="38" cy="4" r="2.2" fill="#3b2619"/>
    <!-- Lavender bundle -->
    <g transform="translate(10, 6)">
      <path d="M0 0 L-8 44 M0 0 L0 48 M0 0 L7 43" stroke="#5c6e4f" stroke-width="2" stroke-linecap="round"/>
      <ellipse cx="-8" cy="42" rx="3.5" ry="7" fill="#8b73a8"/>
      <ellipse cx="0" cy="46" rx="4" ry="8" fill="#9a82ba"/>
      <ellipse cx="7" cy="41" rx="3.5" ry="7" fill="#7a6396"/>
      <rect x="-4" y="10" width="8" height="3" fill="#c79e63"/>
    </g>
    <!-- Dried golden wheat bundle -->
    <g transform="translate(38, 6)">
      <path d="M0 0 L-5 36 M0 0 L1 40 M0 0 L6 35" stroke="#b58d4a" stroke-width="1.8" stroke-linecap="round"/>
      <ellipse cx="-5" cy="36" rx="3" ry="6" fill="#d9b266"/>
      <ellipse cx="1" cy="40" rx="3" ry="6" fill="#e6c37a"/>
      <ellipse cx="6" cy="35" rx="3" ry="6" fill="#c9a055"/>
    </g>
  </g>

  <!-- Right Cabin Wall: Top-Language Bookshelf -->
  <g>
    {books_svg}
    <!-- Small Potted Plant on Shelf -->
    <rect x="838" y="104" width="22" height="18" rx="2" fill="#a85c3a" stroke="#2e1b12" stroke-width="1.2"/>
    <rect x="835" y="101" width="28" height="4" rx="1" fill="#c26f48" stroke="#2e1b12" stroke-width="1"/>
    <path d="M849 101 Q840 86 835 91 Q843 96 849 101 Z" fill="#6f9c54"/>
    <path d="M849 101 Q849 80 854 86 Q852 94 849 101 Z" fill="#82b064"/>
    <path d="M849 101 Q860 86 864 92 Q856 97 849 101 Z" fill="#5e8747"/>
    <!-- Wooden Shelf Plank -->
    <rect x="684" y="122" width="194" height="10" rx="2" fill="#7c563b" stroke="#24170f" stroke-width="1.4"/>
    <rect x="700" y="132" width="8" height="12" fill="#4f3523"/>
    <rect x="854" y="132" width="8" height="12" fill="#4f3523"/>
  </g>

  <!-- Cozy Corner Bed & Sleeping Tabby Cat -->
  <g transform="translate(672, 232)">
    <!-- Cushion & Pillow -->
    <rect x="0" y="54" width="208" height="54" rx="6" fill="#593d2b" stroke="#24170f" stroke-width="1.5"/>
    <rect x="6" y="42" width="196" height="24" rx="8" fill="#d9cbb3" stroke="#7d6e58" stroke-width="1.2"/>
    <ellipse cx="38" cy="36" rx="30" ry="15" fill="#e8decb" stroke="#998a74" stroke-width="1.2"/>
    <!-- Plaid Throw Blanket -->
    <path d="M82 44 L198 44 Q204 44 204 54 L204 94 L82 94 Z" fill="#a67c52" stroke="#3b281a" stroke-width="1.2"/>
    <g stroke="#6b492e" stroke-width="1.4" opacity="0.45">
      <line x1="106" y1="45" x2="106" y2="93"/>
      <line x1="138" y1="45" x2="138" y2="93"/>
      <line x1="170" y1="45" x2="170" y2="93"/>
      <line x1="83" y1="62" x2="203" y2="62"/>
      <line x1="83" y1="78" x2="203" y2="78"/>
    </g>
    <!-- Sleeping Orange Tabby Cat -->
    <g transform="translate(62, 6)">
      <!-- Curled Body -->
      <ellipse cx="52" cy="32" rx="34" ry="17" fill="#db8b44" stroke="#472a13" stroke-width="1.4"/>
      <!-- Tabby Stripes -->
      <path d="M36 17 Q40 24 38 30 M50 15 Q54 22 52 29 M64 17 Q68 24 65 30" stroke="#9c561e" stroke-width="3" stroke-linecap="round" fill="none"/>
      <!-- Curled Tail -->
      <path d="M82 32 Q98 34 94 44 Q86 50 70 46" fill="none" stroke="#c77734" stroke-width="7" stroke-linecap="round"/>
      <!-- Head & Ears -->
      <circle cx="24" cy="34" r="14" fill="#e6974e" stroke="#472a13" stroke-width="1.4"/>
      <polygon points="13,25 16,13 23,22" fill="#e6974e" stroke="#472a13" stroke-width="1.2"/>
      <polygon points="27,22 33,13 36,25" fill="#e6974e" stroke="#472a13" stroke-width="1.2"/>
      <!-- Sleeping Eyes & Nose -->
      <path d="M16 34 Q19 37 22 34 M27 34 Q30 37 33 34" stroke="#3b2210" stroke-width="1.6" fill="none" stroke-linecap="round"/>
      <polygon points="23,37 26,37 24.5,39" fill="#d97575"/>
      <!-- Floating Zzz -->
      <text class="z1" x="24" y="8" fill="#eddab7" font-size="10" font-family="monospace" font-weight="bold">z</text>
      <text class="z2" x="34" y="1" fill="#eddab7" font-size="12" font-family="monospace" font-weight="bold">Z</text>
      <text class="z3" x="45" y="-6" fill="#eddab7" font-size="14" font-family="monospace" font-weight="bold">Z</text>
    </g>
  </g>

  <!-- Wooden Desk Foreground -->
  <path d="M16 296 L658 296 L674 378 L16 378 Z" fill="url(#deskGrad)" stroke="#24170f" stroke-width="1.5"/>
  <line x1="16" y1="304" x2="658" y2="304" stroke="#966a4b" stroke-width="1.5" opacity="0.5"/>

  <!-- Laptop Displaying Live Git Commits -->
  <g>
    <!-- Screen Lid -->
    <rect x="234" y="182" width="260" height="114" rx="7" fill="#2c3038" stroke="#16181c" stroke-width="2"/>
    <rect x="243" y="191" width="242" height="96" rx="3" fill="#17191c"/>
    <text x="252" y="207" fill="#8fb573" font-size="9.5" font-weight="bold" font-family="monospace">$ git log --oneline -n 4</text>
    {commits_svg}
    <rect class="cursor" x="252" y="274" width="6" height="9" fill="#d9a75a"/>
    <!-- Keyboard Base -->
    <polygon points="222,296 506,296 518,312 210,312" fill="#4f5661" stroke="#1f2329" stroke-width="1.5"/>
    <polygon points="234,299 494,299 500,307 228,307" fill="#2b3038"/>
    <rect x="336" y="308" width="56" height="3" rx="1" fill="#6b7380"/>
  </g>

  <!-- Steaming Ceramic Mug -->
  <g transform="translate(520, 272)">
    <path d="M24 6 Q33 6 33 14 Q33 22 24 22" fill="none" stroke="#d9cbb3" stroke-width="3.5"/>
    <rect x="0" y="0" width="25" height="29" rx="4" fill="#e8decb" stroke="#594a3a" stroke-width="1.3"/>
    <ellipse cx="12.5" cy="2" rx="11" ry="3" fill="#5e3c23"/>
    <path class="s1" d="M8 -5 Q4 -12 9 -18" fill="none" stroke="#f5efe6" stroke-width="1.6" stroke-linecap="round"/>
    <path class="s2" d="M16 -6 Q20 -13 15 -20" fill="none" stroke="#f5efe6" stroke-width="1.6" stroke-linecap="round"/>
  </g>

  <!-- Jar of Daisies -->
  <g transform="translate(566, 250)">
    <path d="M12 24 L4 6 M12 24 L12 2 M12 24 L20 7" stroke="#5c8248" stroke-width="1.8"/>
    <!-- Daisies -->
    <circle cx="4" cy="6" r="4.5" fill="#fffdf7"/>
    <circle cx="4" cy="6" r="2" fill="#e6b43c"/>
    <circle cx="12" cy="2" r="5" fill="#fffdf7"/>
    <circle cx="12" cy="2" r="2.2" fill="#e6b43c"/>
    <circle cx="20" cy="7" r="4.5" fill="#fffdf7"/>
    <circle cx="20" cy="7" r="2" fill="#e6b43c"/>
    <!-- Glass Jar -->
    <rect x="2" y="24" width="20" height="26" rx="5" fill="#c7dce3" fill-opacity="0.45" stroke="#eef5f7" stroke-width="1.2"/>
    <rect x="5" y="21" width="14" height="4" rx="1" fill="#d9e8ed" fill-opacity="0.6"/>
  </g>

  <!-- Open Field Journal -->
  <g transform="translate(544, 314)">
    <polygon points="0,12 48,4 94,12 88,36 46,30 6,36" fill="#f2e6cf" stroke="#5c432c" stroke-width="1.3"/>
    <line x1="48" y1="4" x2="46" y2="30" stroke="#9e8767" stroke-width="1.2"/>
    <g stroke="#b8a484" stroke-width="1">
      <line x1="12" y1="16" x2="40" y2="12"/>
      <line x1="11" y1="22" x2="39" y2="18"/>
      <line x1="55" y1="12" x2="82" y2="16"/>
      <line x1="54" y1="18" x2="80" y2="22"/>
    </g>
  </g>

  <!-- Subtle Footer inside Frame -->
  <text x="450" y="368" text-anchor="middle" fill="#c9b497" opacity="0.65" font-size="9.5" font-family="monospace">cultivating quietly • updated {updated} • weather via open-meteo.com</text>
</svg>
"""
    with open("valley.svg", "w", encoding="utf-8") as f:
        f.write(svg)


def generate_stats_svg(stats):
    items = [
        (fmt_num(stats["commits"]), "COMMITS (1Y)"),
        (fmt_num(stats["prs"]), "PULL REQUESTS"),
        (fmt_num(stats["stars"]), "STARS"),
        (f'{stats["streak"]}D', "BEST STREAK"),
    ]
    xs = [125, 342, 558, 775]
    dots = [233, 450, 667]

    cells = []
    for (val, label), x in zip(items, xs):
        cells.append(
            f'<text x="{x}" y="35" text-anchor="middle" fill="#f0e6d2" '
            f'font-size="18" font-weight="700" font-family="-apple-system, BlinkMacSystemFont, Segoe UI, sans-serif">{val}</text>'
            f'<text x="{x}" y="52" text-anchor="middle" fill="#9c8f7a" '
            f'font-size="10" letter-spacing="1.2" font-family="monospace">{label}</text>'
        )

    dividers = "\n".join(
        f'<circle cx="{dx}" cy="36" r="2.2" fill="#d9a75a" opacity="0.65"/>'
        for dx in dots
    )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 72" width="900" height="72">
  <rect x="0.5" y="0.5" width="899" height="71" rx="10" fill="#11151c" stroke="#30363d"/>
  <rect x="14" y="1" width="872" height="1.5" fill="#d9a75a" opacity="0.35"/>
  {"".join(cells)}
  {dividers}
</svg>
"""
    with open("stats.svg", "w", encoding="utf-8") as f:
        f.write(svg)


def main():
    temp, code, is_day = get_weather()
    stats, commits, top_langs = get_github_data()
    generate_valley_svg(temp, code, is_day, commits, top_langs)
    generate_stats_svg(stats)


if __name__ == "__main__":
    main()
