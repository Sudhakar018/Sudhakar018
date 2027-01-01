import html
import json
import math
import os
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from PIL import Image, ImageDraw, ImageFont, ImageOps

# ===== CONFIGURE YOUR LOCATION & TAGLINE =====
CITY = "Tokyo~Japan"
LAT = 13.0827
LON = 80.2707
QUOTE = "Cultivating quiet, reliable software"
# =============================================

USERNAME = os.environ.get("GITHUB_USERNAME", "Sudhakar018")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
W, H = 1200, 514
NUM_FRAMES = 16


def fmt_num(n):
    return f"{n / 1000:.1f}K" if n >= 1000 else str(n)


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
                weeks { contributionDays { contributionCount } }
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
                        best = max(best, cur)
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


def load_font(size, bold=False):
    candidates = (
        [
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
        ]
        if bold
        else [
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
        ]
    )
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def find_bg_image(is_day):
    exts = (".png", ".jpg", ".jpeg", ".webp")
    files = sorted(
        f for f in os.listdir(".")
        if f.lower().endswith(exts) and not f.lower().startswith(("valley.", "stats."))
    )
    preferred = "day" if is_day else "night"
    fallback = "night" if is_day else "day"
    for prefix in (preferred, fallback):
        for f in files:
            if f.lower().startswith(prefix):
                return f
    return files[0] if files else None


def weather_label(code, is_day):
    if code in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82, 95, 96, 99):
        return ("STORM" if code >= 95 else "RAIN"), True
    if code in (1, 2, 3, 45, 48):
        return ("MIST" if code in (45, 48) else "SOFT CLOUDS"), False
    return ("GOLDEN BREEZE" if is_day else "STARRY NIGHT"), False


def make_rounded_mask(width, height, radius):
    mask = Image.new("L", (width, height), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, width - 1, height - 1), radius=radius, fill=255)
    return mask


def generate_valley_webp(temp, code, is_day, commits):
    bg_path = find_bg_image(is_day)
    if bg_path:
        with Image.open(bg_path) as raw:
            base = ImageOps.fit(raw.convert("RGB"), (W, H), method=Image.Resampling.LANCZOS)
    else:
        base = Image.new("RGB", (W, H), (42, 29, 21))

    label, is_rain = weather_label(code, is_day)
    weather_text = f"{CITY.upper()}  •  {temp}°C  •  {label}"
    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    footer_text = f"{QUOTE.lower()}  •  updated {updated}  •  weather via open-meteo.com"

    f_term_sm = load_font(9, bold=False)
    f_term = load_font(10, bold=False)
    f_term_b = load_font(10, bold=True)
    f_badge = load_font(12, bold=True)
    f_footer = load_font(11, bold=False)
    f_z1 = load_font(13, bold=True)
    f_z2 = load_font(16, bold=True)
    f_z3 = load_font(19, bold=True)

    # Pre-draw static overlays once (bottom gradient, weather plaque, laptop terminal)
    static_base = base.copy()
    sd = ImageDraw.Draw(static_base, "RGBA")

    # Subtle bottom dark gradient so footer reads cleanly
    for dy in range(56):
        alpha = int(165 * (dy / 55) ** 1.4)
        y = H - 56 + dy
        sd.line((0, y, W, y), fill=(13, 9, 6, alpha))

    # Subtle rainy dim inside open window if raining
    if is_rain:
        sd.rectangle((182, 54, 686, 352), fill=(24, 39, 56, 68))

    # Live Weather Plaque on Left Windowsill
    bx1, by1, bx2, by2 = 66, 366, 358, 396
    sd.rounded_rectangle(
        (bx1, by1, bx2, by2),
        radius=7,
        fill=(24, 17, 12, 224),
        outline=(207, 164, 99, 150),
        width=1,
    )
    dot_col = (242, 197, 107, 255) if is_day else (165, 200, 240, 255)
    sd.ellipse((bx1 + 12, by1 + 11, bx1 + 20, by1 + 19), fill=dot_col)
    sd.text((bx1 + 28, by1 + 8), weather_text, font=f_badge, fill=(243, 229, 204, 255))

    # Laptop Screen Live Terminal Box (fitted inside the matte-black bezel)
    sx1, sy1, sx2, sy2 = 497, 296, 682, 401
    sd.rounded_rectangle((sx1, sy1, sx2, sy2), radius=3, fill=(19, 22, 26, 232))
    # Window dots + handle
    sd.ellipse((sx1 + 7, sy1 + 6, sx1 + 11, sy1 + 10), fill=(217, 119, 87, 230))
    sd.ellipse((sx1 + 15, sy1 + 6, sx1 + 19, sy1 + 10), fill=(224, 178, 99, 230))
    sd.ellipse((sx1 + 23, sy1 + 6, sx1 + 27, sy1 + 10), fill=(143, 181, 115, 230))
    sd.text((sx2 - 7, sy1 + 4), f"@{USERNAME}", font=f_term_sm, fill=(116, 125, 138, 255), anchor="ra")

    sd.text((sx1 + 7, sy1 + 18), "$ git log --oneline", font=f_term_b, fill=(143, 181, 115, 255))

    cy = sy1 + 33
    for sha, msg in commits[:4]:
        short_msg = msg[:19] + ("…" if len(msg) > 19 else "")
        sd.text((sx1 + 7, cy), sha, font=f_term, fill=(224, 178, 99, 255))
        sd.text((sx1 + 48, cy), short_msg, font=f_term, fill=(222, 218, 210, 255))
        cy += 14

    sd.text((sx1 + 7, sy2 - 15), "$", font=f_term_b, fill=(143, 181, 115, 255))

    # Footer caption
    sd.text((W // 2, H - 18), footer_text, font=f_footer, fill=(235, 219, 192, 195), anchor="mm")

    mask = make_rounded_mask(W, H, 18)
    canvas_bg = Image.new("RGB", (W, H), (13, 17, 23))

    # Particle seeds (x, y, phase_offset, size)
    fireflies = [
        (250, 285, 0.00, 3.0),
        (345, 260, 0.28, 2.6),
        (430, 305, 0.52, 2.4),
        (595, 272, 0.74, 2.8),
        (652, 235, 0.16, 2.2),
        (300, 225, 0.62, 2.2),
    ]
    raindrops = [
        (215, 0.05), (275, 0.38), (340, 0.71), (410, 0.19),
        (475, 0.54), (540, 0.86), (605, 0.31), (660, 0.64),
    ]

    frames = []
    for i in range(NUM_FRAMES):
        t = i / NUM_FRAMES
        frame = static_base.copy()
        d = ImageDraw.Draw(frame, "RGBA")

        # 1. Blinking cursor in laptop terminal
        if i % 8 < 5:
            d.rectangle((sx1 + 17, sy2 - 14, sx1 + 23, sy2 - 5), fill=(224, 178, 99, 255))

        # 2. Animated Window Atmosphere (Rain / Fireflies / Golden Sun Dust)
        if is_rain:
            for rx, off in raindrops:
                p = (t + off) % 1.0
                y1 = 62 + p * 255
                x1 = rx - p * 34
                alpha = int(175 * math.sin(math.pi * p))
                d.line((x1, y1, x1 - 8, y1 + 24), fill=(210, 232, 248, alpha), width=2)
        elif not is_day:
            for fx, fy, off, r in fireflies:
                ang = 2 * math.pi * ((t + off) % 1.0)
                px = fx + math.sin(ang) * 11
                py = fy + math.cos(ang * 2) * 6
                glow = 0.25 + 0.75 * (0.5 + 0.5 * math.sin(ang))
                d.ellipse((px - r * 3, py - r * 3, px + r * 3, py + r * 3), fill=(255, 224, 130, int(45 * glow)))
                d.ellipse((px - r * 1.6, py - r * 1.6, px + r * 1.6, py + r * 1.6), fill=(255, 236, 165, int(120 * glow)))
                d.ellipse((px - r, py - r, px + r, py + r), fill=(255, 248, 210, int(235 * glow)))
        else:
            for fx, fy, off, r in fireflies:
                p = (t + off) % 1.0
                px = fx + p * 18
                py = fy - 45 - p * 14
                alpha = int(145 * math.sin(math.pi * p))
                d.ellipse((px - r, py - r, px + r, py + r), fill=(255, 246, 208, alpha))

        # 3. Rising Coffee Mug Steam
        for s_off, sx in ((0.0, 738), (0.5, 748)):
            p = (t + s_off) % 1.0
            alpha = int(135 * math.sin(math.pi * p))
            sy = 374 - p * 34
            sway = math.sin(2 * math.pi * p) * 4
            d.line(
                [(sx + sway, sy), (sx - sway * 0.7, sy - 10), (sx + sway * 0.5, sy - 20)],
                fill=(250, 244, 232, alpha),
                width=2,
            )

        # 4. Floating Sleeping Cat Zzz
        for z_char, z_font, z_off, zx_base in (("z", f_z1, 0.0, 1028), ("Z", f_z2, 0.33, 1040), ("Z", f_z3, 0.66, 1052)):
            p = (t + z_off) % 1.0
            alpha = int(225 * math.sin(math.pi * p))
            zx = zx_base + p * 18
            zy = 352 - p * 44
            d.text((zx, zy), z_char, font=z_font, fill=(247, 233, 206, alpha))

        # Apply clean rounded corners + subtle border matching GitHub dark UI
        out = canvas_bg.copy()
        out.paste(frame, (0, 0), mask)
        ImageDraw.Draw(out).rounded_rectangle((0, 0, W - 1, H - 1), radius=18, outline=(59, 51, 43), width=2)
        frames.append(out)

    frames[0].save(
        "valley.webp",
        format="WEBP",
        save_all=True,
        append_images=frames[1:],
        duration=140,
        loop=0,
        quality=86,
        method=4,
    )


def generate_stats_svg(stats, top_langs):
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
    generate_valley_webp(temp, code, is_day, commits)
    generate_stats_svg(stats, top_langs)


if __name__ == "__main__":
    main()
