import base64
import html
import io
import json
import os
import urllib.request
from collections import Counter
from datetime import datetime, timezone

# ===== CONFIGURE YOUR LOCATION & TAGLINE =====
CITY = "Chennai"
LAT = 13.0827
LON = 80.2707
QUOTE = "Cultivating quiet, reliable software"
# =============================================

USERNAME = os.environ.get("GITHUB_USERNAME", "Sudhakar018")
TOKEN = os.environ.get("GITHUB_TOKEN", "")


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

    try:
        events = fetch_json(
            f"https://api.github.com/users/{USERNAME}/events/public?per_page=30",
            github=True,
        )
        for ev in events:
            if ev.get("type") == "PushEvent":
                for c in ev.get("payload", {}).get("commits", []):
                    sha = c.get("sha", "")[:6]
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
            commits.append(("repo", f"{name} ({pushed[5:]})"))

    top_langs = [l for l, _ in langs.most_common(4)] or ["Python", "Kotlin"]
    return stats, commits[:4], top_langs


def find_image(base_name):
    for ext in ("png", "jpg", "jpeg", "webp"):
        path = f"{base_name}.{ext}"
        if os.path.exists(path):
            return path
    return None


def load_bg_data_uri(is_day):
    path = find_image("day" if is_day else "night") or find_image("day") or find_image("night")
    if not path:
        return None

    # Resize & optimize to crisp 900x386 JPEG so GitHub loads the SVG fast
    try:
        from PIL import Image

        with Image.open(path) as img:
            img = img.convert("RGB")
            img = img.resize((900, 386), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=88, optimize=True)
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            return f"data:image/jpeg;base64,{b64}"
    except Exception:
        ext = path.rsplit(".", 1)[-1].lower()
        mime = "jpeg" if ext in ("jpg", "jpeg") else ext
        with open(path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
        return f"data:image/{mime};base64,{b64}"


def weather_overlay(code, is_day):
    if code in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82, 95, 96, 99):
        label = "STORM" if code >= 95 else "RAIN"
        fx = """
        <rect x="128" y="40" width="402" height="232" fill="#182738" opacity="0.28"/>
        <g stroke="#d2e8f7" stroke-width="1.2" opacity="0.65">
          <line class="rain r1" x1="165" y1="44" x2="154" y2="72"/>
          <line class="rain r2" x1="215" y1="38" x2="204" y2="66"/>
          <line class="rain r3" x1="275" y1="48" x2="264" y2="76"/>
          <line class="rain r1" x1="335" y1="40" x2="324" y2="68"/>
          <line class="rain r2" x1="395" y1="46" x2="384" y2="74"/>
          <line class="rain r3" x1="455" y1="42" x2="444" y2="70"/>
          <line class="rain r1" x1="505" y1="48" x2="494" y2="76"/>
        </g>"""
        return label, fx

    if code in (1, 2, 3, 45, 48):
        label = "MIST" if code in (45, 48) else "SOFT CLOUDS"
    else:
        label = "GOLDEN BREEZE" if is_day else "STARRY NIGHT"

    if is_day:
        # Gentle floating sunlit pollen / golden dust motes
        fx = """
        <g fill="#fff4cc">
          <circle class="mote m1" cx="190" cy="185" r="1.4"/>
          <circle class="mote m2" cx="255" cy="150" r="1.8"/>
          <circle class="mote m3" cx="320" cy="195" r="1.3"/>
          <circle class="mote m1" cx="440" cy="145" r="1.6"/>
          <circle class="mote m2" cx="495" cy="180" r="1.4"/>
          <circle class="mote m3" cx="285" cy="235" r="1.2"/>
        </g>"""
    else:
        # Soft glowing fireflies drifting over the dark wheat field
        fx = """
        <g fill="#ffe899">
          <circle class="ff f1" cx="195" cy="215" r="2.2" filter="url(#glow)"/>
          <circle class="ff f2" cx="268" cy="198" r="2.0" filter="url(#glow)"/>
          <circle class="ff f3" cx="335" cy="224" r="1.8" filter="url(#glow)"/>
          <circle class="ff f1" cx="452" cy="202" r="2.1" filter="url(#glow)"/>
          <circle class="ff f2" cx="498" cy="176" r="1.7" filter="url(#glow)"/>
          <circle class="ff f3" cx="230" cy="170" r="1.6" filter="url(#glow)"/>
        </g>"""
    return label, fx


def build_terminal_lines(commits):
    lines = []
    y = 247
    for sha, msg in commits:
        clean = msg[:22] + ("…" if len(msg) > 22 else "")
        lines.append(
            f'<text x="377" y="{y}" font-size="6.4" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">'
            f'<tspan fill="#e0b263">{html.escape(sha)}</tspan> '
            f'<tspan fill="#d8d4cc">{html.escape(clean)}</tspan></text>'
        )
        y += 11.5
    return "\n".join(lines)


def generate_valley_svg(temp, code, is_day, commits):
    bg_uri = load_bg_data_uri(is_day)
    label, fx = weather_overlay(code, is_day)
    commits_svg = build_terminal_lines(commits)
    weather_text = html.escape(f"{CITY.upper()}  •  {temp}°C  •  {label}")
    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    bg_tag = (
        f'<image href="{bg_uri}" x="0" y="0" width="900" height="386" preserveAspectRatio="xMidYMid slice"/>'
        if bg_uri
        else '<rect width="900" height="386" fill="#2a1d15"/>'
    )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 386" width="900" height="386">
  <defs>
    <clipPath id="frame-clip">
      <rect x="0" y="0" width="900" height="386" rx="14"/>
    </clipPath>
    <clipPath id="win-clip">
      <rect x="130" y="42" width="396" height="226"/>
    </clipPath>
    <clipPath id="screen-clip">
      <rect x="372" y="221" width="138" height="78" rx="2"/>
    </clipPath>
    <filter id="glow" x="-80%" y="-80%" width="260%" height="260%">
      <feGaussianBlur stdDeviation="2.2" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <linearGradient id="vignette" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#000000" stop-opacity="0.12"/>
      <stop offset="78%" stop-color="#000000" stop-opacity="0"/>
      <stop offset="100%" stop-color="#0d0906" stop-opacity="0.58"/>
    </linearGradient>
  </defs>

  <style>
    @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
    @keyframes steam {{
      0% {{ transform: translateY(0px) translateX(0px); opacity: 0; }}
      35% {{ opacity: 0.55; }}
      100% {{ transform: translateY(-20px) translateX(4px); opacity: 0; }}
    }}
    @keyframes floatZ {{
      0% {{ transform: translate(0px, 0px); opacity: 0; }}
      30% {{ opacity: 0.92; }}
      100% {{ transform: translate(10px, -26px); opacity: 0; }}
    }}
    @keyframes firefly {{
      0%, 100% {{ transform: translate(0px, 0px); opacity: 0.15; }}
      50% {{ transform: translate(8px, -10px); opacity: 0.95; }}
    }}
    @keyframes mote {{
      0% {{ transform: translate(0px, 0px); opacity: 0; }}
      50% {{ opacity: 0.7; }}
      100% {{ transform: translate(14px, -12px); opacity: 0; }}
    }}
    @keyframes rainFall {{
      0% {{ transform: translate(0px, -16px); opacity: 0; }}
      20% {{ opacity: 0.75; }}
      100% {{ transform: translate(-24px, 190px); opacity: 0; }}
    }}
    .cursor {{ animation: blink 1.1s infinite; }}
    .s1 {{ animation: steam 3.2s ease-out infinite; }}
    .s2 {{ animation: steam 3.2s ease-out 1.5s infinite; }}
    .z1 {{ animation: floatZ 3.8s ease-out infinite; }}
    .z2 {{ animation: floatZ 3.8s ease-out 1.25s infinite; }}
    .z3 {{ animation: floatZ 3.8s ease-out 2.5s infinite; }}
    .ff {{ animation: firefly 4.4s ease-in-out infinite; }}
    .f2 {{ animation-delay: 1.5s; animation-duration: 5.2s; }}
    .f3 {{ animation-delay: 2.8s; animation-duration: 3.9s; }}
    .mote {{ animation: mote 6s ease-in-out infinite; }}
    .m2 {{ animation-delay: 2s; }}
    .m3 {{ animation-delay: 4s; }}
    .rain {{ animation: rainFall 1.15s linear infinite; }}
    .r2 {{ animation-delay: 0.38s; }}
    .r3 {{ animation-delay: 0.76s; }}
  </style>

  <g clip-path="url(#frame-clip)">
    <!-- Hand-Painted Vinland Cabin Artwork -->
    {bg_tag}

    <!-- Live Weather / Firefly / Dust Atmosphere inside Window -->
    <g clip-path="url(#win-clip)">
      {fx}
    </g>

    <!-- Subtle Cinematic Bottom Vignette -->
    <rect x="0" y="0" width="900" height="386" fill="url(#vignette)"/>

    <!-- Live Git Terminal Inside Laptop Screen -->
    <g clip-path="url(#screen-clip)">
      <rect x="372" y="221" width="138" height="78" fill="#13161a" fill-opacity="0.88"/>
      <!-- Tiny window dots -->
      <circle cx="379" cy="227" r="1.5" fill="#d97757" opacity="0.85"/>
      <circle cx="385" cy="227" r="1.5" fill="#e0b263" opacity="0.85"/>
      <circle cx="391" cy="227" r="1.5" fill="#8fb573" opacity="0.85"/>
      <text x="505" y="229" text-anchor="end" fill="#6d7682" font-size="5.5" font-family="monospace">@{html.escape(USERNAME)}</text>
      <text x="377" y="237" fill="#8fb573" font-size="6.5" font-weight="bold" font-family="ui-monospace, Menlo, Consolas, monospace">$ git log --oneline</text>
      {commits_svg}
      <text x="377" y="293" fill="#8fb573" font-size="6.5" font-family="monospace">$</text>
      <rect class="cursor" x="383" y="287" width="4.2" height="6.8" fill="#e0b263"/>
    </g>

    <!-- Live Weather Wooden Plaque on Left Sill -->
    <g transform="translate(52, 275)">
      <rect x="0" y="0" width="214" height="22" rx="5" fill="#1a120c" fill-opacity="0.86" stroke="#cfa463" stroke-opacity="0.55" stroke-width="1"/>
      <circle cx="13" cy="11" r="3" fill="{"#f2c56b" if is_day else "#a5c8f0"}"/>
      <text x="23" y="14.5" fill="#f3e5cc" font-size="8.8" font-weight="600" letter-spacing="0.5" font-family="ui-monospace, Menlo, Consolas, monospace">{weather_text}</text>
    </g>

    <!-- Animated Coffee Steam above Mug -->
    <g fill="none" stroke="#f7f1e3" stroke-width="1.5" stroke-linecap="round">
      <path class="s1" d="M554 282 Q550 274 555 266"/>
      <path class="s2" d="M562 280 Q566 272 561 264"/>
    </g>

    <!-- Animated Sleeping Cat Zzz -->
    <g fill="#f5e7cc" font-family="ui-monospace, Menlo, Consolas, monospace" font-weight="bold">
      <text class="z1" x="774" y="266" font-size="10">z</text>
      <text class="z2" x="784" y="256" font-size="12">Z</text>
      <text class="z3" x="795" y="245" font-size="14">Z</text>
    </g>

    <!-- Subtle Footer -->
    <text x="450" y="376" text-anchor="middle" fill="#e6d6bc" opacity="0.72" font-size="8.8" letter-spacing="0.4" font-family="ui-monospace, Menlo, Consolas, monospace">{html.escape(QUOTE.lower())}  •  updated {updated}  •  weather via open-meteo.com</text>
  </g>

  <!-- Crisp GitHub-Matched Border -->
  <rect x="0.5" y="0.5" width="899" height="385" rx="14" fill="none" stroke="#3b332b" stroke-width="1.2"/>
</svg>
"""
    with open("valley.svg", "w", encoding="utf-8") as f:
        f.write(svg)


def generate_stats_svg(stats, top_langs):
    # Clean warm-amber SVG icons + values
    cards = [
        (
            122,
            fmt_num(stats["commits"]),
            "COMMITS (1Y)",
            '<circle cx="10" cy="10" r="3" fill="none" stroke="#d9a75a" stroke-width="1.8"/><line x1="2" y1="10" x2="7" y2="10" stroke="#d9a75a" stroke-width="1.8"/><line x1="13" y1="10" x2="18" y2="10" stroke="#d9a75a" stroke-width="1.8"/>',
        ),
        (
            340,
            fmt_num(stats["prs"]),
            "PULL REQUESTS",
            '<circle cx="6" cy="5" r="2.2" fill="none" stroke="#d9a75a" stroke-width="1.7"/><circle cx="6" cy="15" r="2.2" fill="none" stroke="#d9a75a" stroke-width="1.7"/><circle cx="15" cy="15" r="2.2" fill="none" stroke="#d9a75a" stroke-width="1.7"/><line x1="6" y1="7.5" x2="6" y2="12.5" stroke="#d9a75a" stroke-width="1.7"/><path d="M15 12.5 V8 Q15 5 11.5 5 H9.5" fill="none" stroke="#d9a75a" stroke-width="1.7"/>',
        ),
        (
            558,
            fmt_num(stats["stars"]),
            "STARS EARNED",
            '<polygon points="10,2 12.5,7.2 18,7.9 14,11.8 15,17.3 10,14.6 5,17.3 6,11.8 2,7.9 7.5,7.2" fill="none" stroke="#d9a75a" stroke-width="1.6" stroke-linejoin="round"/>',
        ),
        (
            776,
            f'{stats["streak"]}D',
            "BEST STREAK",
            '<path d="M10 2 C10 2 15.5 6.8 15.5 11.5 C15.5 14.8 13 17.5 10 17.5 C7 17.5 4.5 14.8 4.5 11.5 C4.5 9.2 5.8 7.2 7 6 C7 8 8.3 9 9.5 8.2 C8.8 5.8 10 2 10 2 Z" fill="none" stroke="#d9a75a" stroke-width="1.6" stroke-linejoin="round"/>',
        ),
    ]

    cells = []
    for cx, val, label, icon in cards:
        cells.append(
            f'<g transform="translate({cx - 50}, 16)">{icon}</g>'
            f'<text x="{cx - 22}" y="32" fill="#f3e9d7" font-size="18" font-weight="700" '
            f'font-family="-apple-system, BlinkMacSystemFont, Segoe UI, sans-serif">{val}</text>'
            f'<text x="{cx - 22}" y="47" fill="#9e907b" font-size="9.2" letter-spacing="1.1" '
            f'font-family="ui-monospace, Menlo, Consolas, monospace">{label}</text>'
        )

    dividers = "\n".join(
        f'<line x1="{dx}" y1="18" x2="{dx}" y2="48" stroke="#30363d" stroke-width="1"/>'
        for dx in (225, 444, 663)
    )

    # Bottom language & motto strip
    lang_str = "  •  ".join(top_langs[:4])

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 94" width="900" height="94">
  <defs>
    <linearGradient id="cardBg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#14181f"/>
      <stop offset="100%" stop-color="#0f1319"/>
    </linearGradient>
    <linearGradient id="topAccent" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#d9a75a" stop-opacity="0"/>
      <stop offset="50%" stop-color="#d9a75a" stop-opacity="0.65"/>
      <stop offset="100%" stop-color="#d9a75a" stop-opacity="0"/>
    </linearGradient>
  </defs>

  <rect x="0.5" y="0.5" width="899" height="93" rx="12" fill="url(#cardBg)" stroke="#30363d"/>
  <rect x="24" y="1" width="852" height="1.5" fill="url(#topAccent)"/>

  {"".join(cells)}
  {dividers}

  <!-- Subtle Bottom Strip -->
  <line x1="22" y1="63" x2="878" y2="63" stroke="#252b34" stroke-width="1"/>
  <text x="28" y="81" fill="#b5a58d" font-size="10" font-style="italic" font-family="Georgia, serif">“I have no enemies.” — {html.escape(QUOTE)}</text>
  <text x="872" y="81" text-anchor="end" fill="#d9a75a" font-size="9.5" letter-spacing="0.6" font-family="ui-monospace, Menlo, Consolas, monospace">CRAFT: {html.escape(lang_str.upper())}</text>
</svg>
"""
    with open("stats.svg", "w", encoding="utf-8") as f:
        f.write(svg)


def main():
    temp, code, is_day = get_weather()
    stats, commits, top_langs = get_github_data()
    generate_valley_svg(temp, code, is_day, commits)
    generate_stats_svg(stats, top_langs)


if __name__ == "__main__":
    main()
