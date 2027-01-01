"""Builds assets/banner.svg: a living Chennai coastline with a mesh network overhead."""
import json, os, random, urllib.request
from datetime import datetime, timedelta, timezone
from html import escape

USER = "Sudhakar018"
TAGLINE = "Computer science student building from Chennai"
REPOS = ["meshlink-manet-chat", "sentinelgate"]
W, H = 900, 420

def get(url):
    head = {"User-Agent": USER}
    if "api.github.com" in url and os.getenv("GITHUB_TOKEN"):
        head["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=head), timeout=15) as r:
            return json.load(r)
    except Exception as e:
        print("skipped", url, e)
        return None

now = datetime.now(timezone(timedelta(hours=5, minutes=30)))
random.seed(18)

wx = (get("https://api.open-meteo.com/v1/forecast?latitude=13.08&longitude=80.27"
          "&current=temperature_2m,weather_code") or {}).get("current", {})
code, temp = wx.get("weather_code", 0), wx.get("temperature_2m")
rain = code >= 51

h = now.hour
if 5 <= h < 8:    sky, orb, night = ("#3b3a78", "#f29b7f"), "#ffd9a0", False
elif 8 <= h < 17: sky, orb, night = ("#2f7fc1", "#a9dcef"), "#fff3b0", False
elif 17 <= h < 19: sky, orb, night = ("#46286b", "#ee7b5b"), "#ffb36b", False
else:             sky, orb, night = ("#070b24", "#1d2f5e"), "#e8ecff", True

def text(x, y, s, size, fill="#fff", extra=""):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" {extra}>{escape(s)}</text>'

o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
     'font-family="Trebuchet MS, Verdana, sans-serif">',
     f'<defs><linearGradient id="s" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{sky[0]}"/>'
     f'<stop offset="1" stop-color="{sky[1]}"/></linearGradient>'
     f'<clipPath id="c"><rect width="{W}" height="{H}" rx="14"/></clipPath></defs>',
     f'<g clip-path="url(#c)"><rect width="{W}" height="{H}" fill="url(#s)"/>']

if night:
    for _ in range(70):
        o.append(f'<circle cx="{random.randint(0,W)}" cy="{random.randint(0,240)}" r="1" fill="#fff">'
                 f'<animate attributeName="opacity" values=".2;1;.2" dur="{random.uniform(2,6):.1f}s" '
                 'repeatCount="indefinite"/></circle>')
o.append(f'<circle cx="825" cy="62" r="26" fill="{orb}"/>')

# Mesh network: packets hop between nodes
nodes = [(470,120),(545,70),(610,155),(690,95),(755,175),(845,135),(550,215),(680,225)]
links = [(0,1),(0,2),(1,3),(2,3),(2,6),(3,4),(4,5),(3,5),(6,7),(7,4),(0,6)]
for a, b in links:
    (x1,y1), (x2,y2) = nodes[a], nodes[b]
    o.append(f'<path d="M{x1} {y1}L{x2} {y2}" stroke="#bfe9ff" stroke-opacity=".35" fill="none"/>')
for i, (a, b) in enumerate(links[::2]):
    (x1,y1), (x2,y2) = nodes[a], nodes[b]
    o.append(f'<circle r="4" fill="#ffd166"><animateMotion dur="{2+i*.4:.1f}s" '
             f'repeatCount="indefinite" path="M{x1} {y1}L{x2} {y2}"/></circle>')
for i, (x, y) in enumerate(nodes):
    o.append(f'<circle cx="{x}" cy="{y}" r="6" fill="#7ff0d4"/>'
             f'<circle cx="{x}" cy="{y}" r="6" fill="none" stroke="#7ff0d4">'
             f'<animate attributeName="r" values="6;20" dur="3s" begin="{i*.35}s" repeatCount="indefinite"/>'
             f'<animate attributeName="opacity" values=".8;0" dur="3s" begin="{i*.35}s" '
             'repeatCount="indefinite"/></circle>')

# Skyline
x = 0
while x < W:
    bw, bh = random.randint(28, 62), random.randint(30, 85)
    o.append(f'<rect x="{x}" y="{310-bh}" width="{bw}" height="{bh}" fill="#0c1430"/>')
    for wy in range(310-bh+8, 302, 14):
        for wx_ in range(x+6, x+bw-6, 11):
            if random.random() < (.35 if night else .1):
                o.append(f'<rect x="{wx_}" y="{wy}" width="4" height="6" fill="#ffd98a"/>')
    x += bw + 3

# Lighthouse with sweeping beam
o.append('<path d="M858 218L600 185V250Z" fill="#fff6c2" opacity=".12">'
         '<animate attributeName="opacity" values="0;.22;0" dur="4s" repeatCount="indefinite"/></path>'
         '<path d="M848 310L852 225H866L870 310Z" fill="#e8e3da"/>'
         '<path d="M850 268H868L869 285H849Z" fill="#c8443c"/>'
         '<rect x="850" y="212" width="18" height="13" fill="#ffd166"/>')

# Sea
o.append(f'<rect y="310" width="{W}" height="110" fill="#0a2342"/>')
for i in range(5):
    y = 320 + i*22
    wave = f"M-80 {y}" + "q20 -6 40 0t40 0" * 14
    o.append(f'<path d="{wave}" fill="none" stroke="#4f8fc0" stroke-opacity=".4">'
             f'<animateTransform attributeName="transform" type="translate" from="0 0" to="80 0" '
             f'dur="{4+i}s" repeatCount="indefinite"/></path>')

if rain:
    for _ in range(90):
        rx, ry = random.randint(0, W), random.randint(-H, 0)
        o.append(f'<path d="M{rx} {ry}l-3 12" stroke="#cfe8ff" stroke-opacity=".5">'
                 f'<animateTransform attributeName="transform" type="translate" from="0 0" to="-100 {H*2}" '
                 f'dur="{random.uniform(1.2,2):.1f}s" repeatCount="indefinite"/></path>')

# Headline
o.append(text(40, 78, "Sudhakar", 48, extra='font-weight="bold"'))
o.append(text(42, 110, TAGLINE, 17, "#e4ecff"))
status = f"Chennai {now:%d %b, %H:%M}" + (f", {temp:.0f}°C" if temp is not None else "")
o.append(text(42, 136, status, 13, "#c3d0f0"))

# Project cards with live data
for i, name in enumerate(REPOS):
    info = get(f"https://api.github.com/repos/{USER}/{name}") or {}
    commits = get(f"https://api.github.com/repos/{USER}/{name}/commits?per_page=1") or []
    msg = commits[0]["commit"]["message"].splitlines()[0] if commits else "View the repository"
    if len(msg) > 46: msg = msg[:45] + "…"
    x = 40 + i*420
    o.append(f'<rect x="{x}" y="330" width="400" height="72" rx="10" fill="#06112b" '
             'fill-opacity=".88" stroke="#7ff0d4" stroke-opacity=".5"/>')
    o.append(text(x+18, 358, name, 18, extra='font-weight="bold"'))
    if info.get("language"):
        o.append(text(x+382, 358, info["language"], 13, "#ffd166", 'text-anchor="end"'))
    o.append(text(x+18, 385, msg, 13, "#b9c8ea"))

o.append("</g></svg>")
os.makedirs("assets", exist_ok=True)
open("assets/banner.svg", "w", encoding="utf-8").write("".join(o))
