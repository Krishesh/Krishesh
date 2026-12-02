#!/usr/bin/env python3
"""
fishtail.py - the art behind github.com/Krishesh

Draws a Machhapuchhre (the "fishtail", 6,993 m, above Pokhara) profile set
from the Selly Nepal himal mark, in two moods: dawn (light) and night (dark).

  python fishtail.py static            # hero, route, pack list (no network)
  python fishtail.py contrib           # contribution mountain (needs GITHUB_TOKEN, USERNAME)
  python fishtail.py contrib --demo    # contribution mountain from fake data

Standard library only, so it runs on a bare GitHub Actions runner.
"""
import json
import math
import os
import random
import re
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone

NPT = timezone(timedelta(hours=5, minutes=45))

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.environ.get("FISHTAIL_OUT") or os.path.join(ROOT, "assets")

SANS = "'Segoe UI', -apple-system, BlinkMacSystemFont, 'Helvetica Neue', Ubuntu, Arial, 'Nirmala UI', 'Kohinoor Devanagari', 'Noto Sans Devanagari', sans-serif"
MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace"
SUMMIT_M = 6993

# Selly Nepal palette: ink #233030, saffron #f6a22d, leaf #2a8d7a, sky #68c3d4, sage #8eb2ab, mint #d9f2e6
THEMES = {
    "dawn": dict(
        sky=[("0", "#1d3238"), ("0.45", "#4d7a80"), ("0.78", "#d9a89a"), ("1", "#f6c27a")],
        glow="#ffd08a", snow_top="#fff8ef", snow_mid="#f3e3d6", snow_low="#8eb2ab",
        rim="#ffffff", shade="#5f7f86", alpen="#f6a22d", ink_line="#233030",
        hills=["#5e8f88", "#2f6a62", "#1f4a45"], lake_top="#9cc7c9", lake_bot="#4d7a80",
        text="#ffffff", sub="#e9f3ef", accent="#f6a22d", card="#ffffff", card_ink="#233030",
        card_sub="#4f6664", card_line="#d9e4e1", chip="#eef6f2", chip_ink="#233030",
        stars=0, flag_alpha=1.0,
        t_face=["#2a8d7a", "#5f8f86", "#8ea6a2", "#c3d0ce"],
        snow=["#f1f7f4", "#fbefdc", "#f9d49b", "#f6a22d"],
        bg_contrib="#ffffff",
    ),
    "night": dict(
        sky=[("0", "#05090a"), ("0.55", "#0f1c1c"), ("1", "#233030")],
        glow="#68c3d4", snow_top="#e9f6fb", snow_mid="#b9d3dc", snow_low="#3b5459",
        rim="#ffffff", shade="#1d2e31", alpen="#68c3d4", ink_line="#d9f2e6",
        hills=["#1d3033", "#132224", "#0b1516"], lake_top="#1a2b2d", lake_bot="#070d0e",
        text="#ffffff", sub="#b9d3cf", accent="#f6a22d", card="#0d1117", card_ink="#e6edf3",
        card_sub="#8eb2ab", card_line="#22303a", chip="#16222a", chip_ink="#d9f2e6",
        stars=140, flag_alpha=0.85,
        t_face=["#1f5a50", "#3b5b58", "#5d716f", "#8a9a99"],
        snow=["#8fb3bd", "#c3dce4", "#e9f6fb", "#68c3d4"],
        bg_contrib="#0d1117",
    ),
}
FLAG = ["#2f6fdf", "#ffffff", "#d7263d", "#2a9d5c", "#f2c230"]  # lungta: sky, air, fire, water, earth


# ---------------------------------------------------------------- helpers
def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def pts(seq):
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in seq)


def load_skyline():
    with open(os.path.join(HERE, "skyline.json")) as f:
        d = json.load(f)
    return d["x"], d["h"]


def sample(xs, hs, t):
    """linear interpolation of the ridge envelope at t in 0..1"""
    if t <= xs[0]:
        return hs[0]
    for i in range(1, len(xs)):
        if t <= xs[i]:
            a = (t - xs[i - 1]) / (xs[i] - xs[i - 1])
            return hs[i - 1] * (1 - a) + hs[i] * a
    return hs[-1]


def himal_path():
    with open(os.path.join(HERE, "himal.svg")) as f:
        return re.search(r'\sd="([^"]+)"', f.read()).group(1)


def svg_open(w, h, title):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{esc(title)}">',
        f"<title>{esc(title)}</title>",
    ]


def write(name, parts):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n</svg>\n")
    print("wrote", name)


def hill_line(rng, x0, x1, base, amp, n=7, step=8):
    phases = [(rng.uniform(0.002, 0.012), rng.uniform(0, 6.28), rng.uniform(0.3, 1)) for _ in range(n)]
    out = []
    x = x0
    while x <= x1 + step:
        y = base - amp * sum(a * math.sin(x * f + p) for f, p, a in phases) / n
        out.append((x, y))
        x += step
    return out


def stars(rng, n, w, hmax):
    s = []
    for i in range(n):
        x, y = rng.uniform(0, w), rng.uniform(0, hmax) ** 1.2 / hmax ** 0.2
        r = rng.choice([0.6, 0.7, 0.9, 1.1, 1.4])
        dur = rng.uniform(2.5, 6.5)
        s.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="#fff" opacity=".8">'
            f'<animate attributeName="opacity" values=".15;.95;.15" dur="{dur:.1f}s" begin="{rng.uniform(0, 5):.1f}s" repeatCount="indefinite"/></circle>'
        )
    return s


def prayer_flags(x0, y0, x1, y1, sag, n, alpha, size=11):
    """a sagging string of lungta between two points"""
    out = [f'<g opacity="{alpha}">']
    curve = []
    for i in range(n + 1):
        t = i / n
        curve.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t + sag * 4 * t * (1 - t)))
    out.append(f'<polyline points="{pts(curve)}" fill="none" stroke="#c9b8a0" stroke-width="1" opacity=".7"/>')
    for i in range(1, n):
        x, y = curve[i]
        c = FLAG[i % 5]
        d = 1.6 + (i % 4) * 0.35
        out.append(
            f'<rect x="{x - size / 2:.1f}" y="{y:.1f}" width="{size}" height="{size * 1.15:.1f}" fill="{c}" opacity=".92">'
            f'<animateTransform attributeName="transform" type="skewX" values="0;6;-4;0" dur="{d:.1f}s" repeatCount="indefinite"/></rect>'
        )
    out.append("</g>")
    return out


# ---------------------------------------------------------------- hero
def hero(theme_name):
    T = THEMES[theme_name]
    W, H = 1200, 460
    rng = random.Random(6993)
    xs, hs = load_skyline()
    # mountain placement (logo is 262.19 x 97.02)
    mx, mw = 400, 760
    mh = mw * 97.02 / 262.19
    base = 372
    top = base - mh
    env = [(mx + x * mw, base - h * mh) for x, h in zip(xs, hs)]
    body = [(mx - 4, base + 40)] + env + [(mx + mw + 4, base + 40)]
    refl = [(mx, base)] + env + [(mx + mw, base)]

    p = svg_open(W, H, "Krishesh Shrestha - Founder & CTO, Selly Nepal. Machhapuchhre at " + theme_name)
    p.append("<defs>")
    p.append('<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">' + "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in T["sky"]) + "</linearGradient>")
    p.append(f'<linearGradient id="snow" x1="0" y1="{top:.0f}" x2="0" y2="{base}" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="{T["snow_top"]}"/><stop offset=".55" stop-color="{T["snow_mid"]}"/><stop offset="1" stop-color="{T["snow_low"]}"/></linearGradient>')
    p.append(f'<linearGradient id="alpen" x1="0" y1="{top:.0f}" x2="0" y2="{base}" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="{T["alpen"]}" stop-opacity=".95"/><stop offset=".5" stop-color="{T["alpen"]}" stop-opacity=".25"/><stop offset="1" stop-color="{T["alpen"]}" stop-opacity="0"/></linearGradient>')
    p.append(f'<linearGradient id="lake" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{T["lake_top"]}"/><stop offset="1" stop-color="{T["lake_bot"]}"/></linearGradient>')
    p.append(f'<radialGradient id="glow" cx="{mx + mw * 0.86:.0f}" cy="{base - 30}" r="420" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="{T["glow"]}" stop-opacity=".75"/><stop offset="1" stop-color="{T["glow"]}" stop-opacity="0"/></radialGradient>')
    p.append(f'<linearGradient id="fade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".55"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
    p.append(f'<linearGradient id="haze" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{T["sky"][-1][1]}" stop-opacity="0"/><stop offset=".7" stop-color="{T["sky"][-1][1]}" stop-opacity=".35"/><stop offset="1" stop-color="{T["sky"][-1][1]}" stop-opacity="0"/></linearGradient>')
    p.append(f'<mask id="reflmask"><rect x="0" y="412" width="{W}" height="{H - 412}" fill="url(#fade)"/></mask>')
    p.append(f'<clipPath id="mtn"><polygon points="{pts(body)}"/></clipPath>')
    p.append(f'<clipPath id="frame"><rect width="{W}" height="{H}" rx="18"/></clipPath>')
    p.append('<filter id="soft"><feGaussianBlur stdDeviation="1.4"/></filter>')
    p.append("</defs>")
    p.append('<g clip-path="url(#frame)">')
    p.append(f'<rect width="{W}" height="{H}" fill="url(#sky)"/>')
    if T["stars"]:
        p += stars(rng, T["stars"], W, 300)
        # moon over the western shoulder
        p.append('<g><circle cx="215" cy="300" r="0" /><circle cx="1090" cy="78" r="24" fill="#f3f1e6"/><circle cx="1100" cy="72" r="24" fill="#05090a" opacity=".93"/>'
                 '<circle cx="1090" cy="78" r="60" fill="#f3f1e6" opacity=".06"/></g>')
    p.append(f'<rect width="{W}" height="{H}" fill="url(#glow)"><animate attributeName="opacity" values=".55;1;.55" dur="9s" repeatCount="indefinite"/></rect>')

    # mountain: snow body, ridge rim light, shadow bands, alpenglow, hand-drawn himal lines on top
    m = ['<g id="massif">', f'<polygon points="{pts(body)}" fill="url(#snow)"/>']
    for dx, dy, op in ((-9, 13, 0.32), (-22, 30, 0.28), (-40, 58, 0.22)):
        m.append(f'<g clip-path="url(#mtn)"><polygon points="{pts(body)}" transform="translate({dx},{dy})" fill="{T["shade"]}" opacity="{op}"/></g>')
    m.append(f'<polygon points="{pts(body)}" fill="url(#alpen)"><animate attributeName="opacity" values=".35;.9;.35" dur="9s" repeatCount="indefinite"/></polygon>')
    sc = mw / 262.19
    m.append(f'<path d="{himal_path()}" transform="translate({mx},{top:.2f}) scale({sc:.5f})" fill="{T["ink_line"]}" opacity=".3"/>')
    m.append("</g>")
    p += m

    # summit marker
    pk_i = max(range(len(hs)), key=lambda i: hs[i])
    pkx, pky = env[pk_i]
    p.append(f'<g font-family="{MONO}" font-size="12" fill="{T["sub"]}" opacity=".9"><line x1="{pkx:.0f}" y1="{pky - 8:.0f}" x2="{pkx:.0f}" y2="{pky - 34:.0f}" stroke="{T["sub"]}" stroke-width="1" stroke-dasharray="2 3"/>'
             f'<text x="{pkx + 8:.0f}" y="{pky - 26:.0f}">माछापुच्छ्रे · 6,993 m</text><text x="{pkx + 8:.0f}" y="{pky - 12:.0f}" opacity=".7">never summited</text></g>')

    # foothills (Sarangkot side) and haze
    hills = []
    for i, (col, b, amp) in enumerate(zip(T["hills"], (350, 378, 398), (34, 26, 18))):
        line = hill_line(rng, -10, W + 10, b, amp)
        poly = [(-10, H)] + line + [(W + 10, H)]
        hills.append(f'<polygon points="{pts(poly)}" fill="{col}"/>')
        if i == 0:
            hills.append(f'<rect x="0" y="{b - 70}" width="{W}" height="110" fill="url(#haze)"/>')
    p += hills
    # tree tips on the nearest ridge
    tl = hill_line(random.Random(11), -10, W + 10, 398, 18)
    trees = []
    for x, y in tl[::2]:
        if rng.random() < 0.55:
            h = rng.uniform(7, 15)
            trees.append(f"M{x:.1f},{y + 2:.1f} l{h * 0.32:.1f},{-h:.1f} l{h * 0.32:.1f},{h:.1f}z")
    p.append(f'<path d="{" ".join(trees)}" fill="{T["hills"][2]}"/>')

    # Phewa
    ly = 412
    p.append(f'<rect x="0" y="{ly}" width="{W}" height="{H - ly}" fill="url(#lake)"/>')
    p.append(f'<g mask="url(#reflmask)" opacity=".5" filter="url(#soft)"><g transform="translate(0,{ly + base - 30}) scale(1,-1)"><polygon points="{pts(refl)}" fill="url(#snow)"/><polygon points="{pts(refl)}" fill="url(#alpen)"/></g></g>')
    for i in range(9):
        y = ly + 8 + i * 5.2
        x = rng.uniform(80, 1000)
        w = rng.uniform(60, 220)
        p.append(f'<line x1="{x:.0f}" y1="{y:.1f}" x2="{x + w:.0f}" y2="{y:.1f}" stroke="#fff" stroke-opacity=".22" stroke-width="1.2" stroke-linecap="round">'
                 f'<animate attributeName="x1" values="{x:.0f};{x + 30:.0f};{x:.0f}" dur="{rng.uniform(5, 9):.1f}s" repeatCount="indefinite"/>'
                 f'<animate attributeName="x2" values="{x + w:.0f};{x + w + 30:.0f};{x + w:.0f}" dur="{rng.uniform(5, 9):.1f}s" repeatCount="indefinite"/></line>')
    # a doonga drifting
    p.append(f'<g><path d="M0,0 q22,10 44,0 l-6,6 h-32z" fill="{T["hills"][2]}"/><line x1="26" y1="-12" x2="18" y2="6" stroke="{T["hills"][2]}" stroke-width="1.4"/>'
             f'<animateTransform attributeName="transform" type="translate" values="300,{ly + 14};330,{ly + 15};300,{ly + 14}" dur="14s" repeatCount="indefinite"/></g>')
    if theme_name == "night":
        # lakeside lights: Nayabazar still compiling
        for i in range(26):
            x = rng.uniform(560, 1180)
            y = ly - rng.uniform(1, 7)
            p.append(f'<circle cx="{x:.0f}" cy="{y:.1f}" r="1.3" fill="#f6a22d"><animate attributeName="opacity" values=".3;1;.3" dur="{rng.uniform(2, 5):.1f}s" begin="{rng.uniform(0, 3):.1f}s" repeatCount="indefinite"/></circle>')

    p += prayer_flags(-6, 14, 330, 6, 46, 18, T["flag_alpha"])

    # words
    p.append(f'<g font-family="{SANS}">')
    p.append(f'<text x="56" y="112" font-family="{MONO}" font-size="12.5" letter-spacing="2" fill="{T["accent"]}">28.495° N · 83.949° E · POKHARA, NEPAL</text>')
    p.append(f'<text x="54" y="164" font-size="46" font-weight="700" fill="{T["text"]}" letter-spacing="-.5">नमस्ते, I\'m Krishesh</text>')
    p.append(f'<text x="56" y="200" font-size="18" fill="{T["sub"]}">Founder &amp; CTO, <tspan font-weight="600" fill="{T["text"]}">Selly Nepal</tspan>. I build software that</text>')
    p.append(f'<text x="56" y="225" font-size="18" fill="{T["sub"]}">Nepali shops actually want to use.</text>')
    p.append("</g>")
    p.append("</g>")
    write(f"hero-{theme_name}.svg", p)


# ---------------------------------------------------------------- route
def route(theme_name):
    T = THEMES[theme_name]
    W, H = 1200, 300
    p = svg_open(W, H, "The route: Nayabazar 827 m, Base Camp Selly Nepal, High Camp now building, Summit 6,993 m")
    rng = random.Random(3)
    x0, x1, y0, y1 = 70, 1130, 236, 70
    # elevation profile with camps; altitude ~ x^1.5 with bumps
    path = []
    n = 120
    for i in range(n + 1):
        t = i / n
        y = y0 - (y0 - y1) * (t ** 1.55) + 7 * math.sin(t * 31) * (1 - t) * t * 2.2
        path.append((x0 + (x1 - x0) * t, y))
    d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in path)
    length = sum(math.dist(path[i], path[i + 1]) for i in range(n))
    camps = [
        (0.0, "827 m", "NAYABAZAR, POKHARA", "where the paper khata lives"),
        (0.36, "BASE CAMP", "SELLY NEPAL", "founder &amp; CTO, our ERP, POS, cards"),
        (0.72, "HIGH CAMP", "AGENTS · MCP · 3D WEB", "what I'm building right now"),
        (1.0, "6,993 m", "MACHHAPUCHHRE", "sacred, never summited. keep climbing"),
    ]
    p.append("<defs>")
    p.append(f'<linearGradient id="trail" x1="0" x2="1"><stop offset="0" stop-color="#2a8d7a"/><stop offset=".6" stop-color="#68c3d4"/><stop offset="1" stop-color="#f6a22d"/></linearGradient>')
    p.append(f'<linearGradient id="area" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#68c3d4" stop-opacity=".22"/><stop offset="1" stop-color="#68c3d4" stop-opacity="0"/></linearGradient>')
    p.append("</defs>")
    p.append(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="16" fill="{T["card"]}" stroke="{T["card_line"]}"/>')
    # altitude grid
    for i, m in enumerate((1000, 2000, 3000, 4000, 5000, 6000, 7000)):
        y = y0 - (m - 827) / (SUMMIT_M - 827) * (y0 - y1)
        if y < 40:
            continue
        p.append(f'<line x1="{x0}" y1="{y:.0f}" x2="{x1}" y2="{y:.0f}" stroke="{T["card_line"]}" stroke-dasharray="2 6"/>')
        p.append(f'<text x="{x0 - 10}" y="{y + 4:.0f}" text-anchor="end" font-family="{MONO}" font-size="10" fill="{T["card_sub"]}">{m // 1000}k</text>')
    p.append(f'<path d="{d} L{x1},{y0 + 30} L{x0},{y0 + 30}Z" fill="url(#area)"/>')
    p.append(f'<path d="{d}" fill="none" stroke="{T["card_line"]}" stroke-width="3" stroke-linecap="round"/>')
    p.append(f'<path id="trailpath" d="{d}" fill="none" stroke="url(#trail)" stroke-width="3" stroke-linecap="round" stroke-dasharray="{length:.0f}" stroke-dashoffset="{length:.0f}">'
             f'<animate attributeName="stroke-dashoffset" values="{length:.0f};0;0" keyTimes="0;.7;1" dur="7s" repeatCount="indefinite"/></path>')
    p.append(f'<circle r="5" fill="#f6a22d" stroke="{T["card"]}" stroke-width="2" opacity="0"><set attributeName="opacity" to="1" begin="0s"/><animateMotion dur="7s" keyPoints="0;1;1" keyTimes="0;.7;1" calcMode="linear" repeatCount="indefinite"><mpath href="#trailpath"/></animateMotion></circle>')
    for t, k, title, sub in camps:
        i = round(t * n)
        x, y = path[i]
        p.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="6.5" fill="{T["card"]}" stroke="{T["card_ink"]}" stroke-width="2"/>')
        if t == 1.0:
            p += [s.replace("<g ", "<g ", 1) for s in prayer_flags(x - 2, y - 30, x + 40, y - 22, 6, 6, 1, 7)]
            p.append(f'<line x1="{x:.0f}" y1="{y - 6:.0f}" x2="{x - 2:.0f}" y2="{y - 32:.0f}" stroke="{T["card_ink"]}" stroke-width="1.4"/>')
        anchor = "start" if t < 0.9 else "end"
        tx = x + (14 if t < 0.9 else -14)
        ty = y + (-74 if t == 0 else 34 if t < 0.5 else -64 if t < 0.9 else 56)
        if t == 0.72:
            ty, tx, anchor = y - 66, x - 14, "end"
        p.append(f'<g font-family="{SANS}" text-anchor="{anchor}">'
                 f'<text x="{tx:.0f}" y="{ty:.0f}" font-family="{MONO}" font-size="11" letter-spacing="1.5" fill="#f6a22d">{k}</text>'
                 f'<text x="{tx:.0f}" y="{ty + 19:.0f}" font-size="15" font-weight="700" fill="{T["card_ink"]}">{title}</text>'
                 f'<text x="{tx:.0f}" y="{ty + 36:.0f}" font-size="12.5" fill="{T["card_sub"]}">{sub}</text></g>')
    p.append(f'<text x="34" y="34" font-family="{MONO}" font-size="11" letter-spacing="2" fill="{T["card_sub"]}">THE ROUTE · LAKESIDE TO THE FISHTAIL</text>')
    write(f"route-{theme_name}.svg", p)


# ---------------------------------------------------------------- pack list
PACK = [
    ("BACKEND", "the rope", ["Python", "Django", "DRF", ".NET", "REST + MCP"]),
    ("FRONTEND", "the map", ["Alpine.js", "Tailwind", "Next.js", "TypeScript", "Three.js"]),
    ("DATA", "the khata", ["PostgreSQL", "SQLite", "Supabase", "IRD billing"]),
    ("SHIP", "the porter", ["AWS EC2", "Vercel", "cPanel", "Linux"]),
    ("AGENTS", "the sherpa", ["Claude", "MCP servers", "Gemma (local)", "ComfyUI"]),
]


def pack(theme_name):
    T = THEMES[theme_name]
    W, H = 1200, 250
    p = svg_open(W, H, "Pack list: " + "; ".join(f"{a}: {', '.join(c)}" for a, _, c in PACK))
    p.append(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="16" fill="{T["card"]}" stroke="{T["card_line"]}"/>')
    p.append(f'<text x="34" y="40" font-family="{MONO}" font-size="11" letter-spacing="2" fill="{T["card_sub"]}">PACK LIST · CARRIED TO EVERY CAMP</text>')
    colw = (W - 68) / len(PACK)
    for i, (head, nick, items) in enumerate(PACK):
        x = 34 + i * colw
        p.append(f'<text x="{x:.0f}" y="80" font-family="{SANS}" font-size="15" font-weight="700" fill="{T["card_ink"]}">{head}</text>')
        p.append(f'<text x="{x:.0f}" y="98" font-family="{SANS}" font-size="12" font-style="italic" fill="#f6a22d">{nick}</text>')
        for j, it in enumerate(items):
            y = 114 + j * 25
            w = 14 + len(it) * 7.3
            p.append(f'<g opacity="0"><animate attributeName="opacity" from="0" to="1" begin="{(i * 5 + j) * 0.05:.2f}s" dur=".5s" fill="freeze"/><rect x="{x:.0f}" y="{y}" width="{w:.0f}" height="20" rx="10" fill="{T["chip"]}"/>'
                     f'<text x="{x + 10:.0f}" y="{y + 14}" font-family="{MONO}" font-size="11.5" fill="{T["chip_ink"]}">{esc(it)}</text></g>')
    write(f"pack-{theme_name}.svg", p)


# ---------------------------------------------------------------- contributions
QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions totalPullRequestContributions
      totalIssueContributions totalPullRequestReviewContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount contributionLevel weekday } }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes { languages(first: 8, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name color } } } }
    }
  }
}"""
LEVEL = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}


def fetch(login, token):
    req = urllib.request.Request(
        os.environ.get("GITHUB_GRAPHQL", "https://api.github.com/graphql"),
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "fishtail"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(json.dumps(data["errors"], indent=2))
    return data["data"]["user"]


def demo_user():
    rng = random.Random(42)
    weeks = []
    start = date.fromordinal(date.today().toordinal() - 364 - (date.today().weekday() + 1) % 7)
    for w in range(53):
        days = []
        for d in range(7):
            dt = date.fromordinal(start.toordinal() + w * 7 + d)
            if dt > date.today():
                continue
            busy = 0.35 + 0.5 * math.sin(w / 8) ** 2
            c = 0 if rng.random() > busy else int(rng.expovariate(1 / 6)) + 1
            days.append({"date": dt.isoformat(), "contributionCount": c, "weekday": d, "contributionLevel": "NONE"})
        weeks.append({"contributionDays": days})
    for wk in weeks:
        for dd in wk["contributionDays"]:
            c = dd["contributionCount"]
            dd["contributionLevel"] = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"][0 if c == 0 else 1 if c < 3 else 2 if c < 6 else 3 if c < 11 else 4]
    total = sum(dd["contributionCount"] for wk in weeks for dd in wk["contributionDays"])
    langs = [("Python", "#3572A5", 50), ("TypeScript", "#3178c6", 18), ("HTML", "#e34c26", 12), ("C#", "#178600", 8), ("Dart", "#00B4AB", 6), ("CSS", "#663399", 6)]
    return {
        "contributionsCollection": {"totalCommitContributions": int(total * .8), "totalPullRequestContributions": 12, "totalIssueContributions": 5,
                                    "totalPullRequestReviewContributions": 3, "restrictedContributionsCount": 0,
                                    "contributionCalendar": {"totalContributions": total, "weeks": weeks}},
        "repositories": {"totalCount": 40, "nodes": [{"languages": {"edges": [{"size": s * 1000, "node": {"name": n, "color": c}} for n, c, s in langs]}}]},
    }


def stats_of(user):
    cal = user["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    total = cal["totalContributions"]
    active = sum(1 for d in days if d["contributionCount"] > 0)
    longest = cur = run = 0
    for d in days:
        run = run + 1 if d["contributionCount"] > 0 else 0
        longest = max(longest, run)
    for i, d in enumerate(reversed(days)):
        if d["contributionCount"] > 0:
            cur += 1
        elif i == 0:
            continue  # today may still be empty
        else:
            break
    best = max(days, key=lambda d: d["contributionCount"]) if days else {"contributionCount": 0, "date": date.today().isoformat()}
    langs = {}
    for repo in user["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            n = e["node"]["name"]
            langs.setdefault(n, [0, e["node"]["color"] or "#8eb2ab"])[0] += e["size"]
    top = sorted(langs.items(), key=lambda kv: -kv[1][0])[:5]
    tot = sum(v[0] for _, v in top) or 1
    return dict(total=total, active=active, days=len(days), longest=longest, current=cur, best=best,
                langs=[(n, v[1], v[0] / tot) for n, v in top], first=days[0]["date"] if days else "", last=days[-1]["date"] if days else "")


def contrib(theme_name, user):
    T = THEMES[theme_name]
    S = stats_of(user)
    xs, hs = load_skyline()
    weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"]
    nW = len(weeks)
    W, H = 1200, 620
    U = (17.2, -5.0)   # one week, up-right
    V = (9.2, 6.6)     # one weekday, down-right
    O = (170, 452)
    cell = 0.84
    ridge = [0.5, 0.74, 0.92, 1.0, 0.92, 0.74, 0.5]

    def corner(w, d, h):
        return (O[0] + w * U[0] + d * V[0], O[1] + w * U[1] + d * V[1] - h)

    def shade(hexc, k):
        r, g, b = (int(hexc[i:i + 2], 16) for i in (1, 3, 5))
        return "#%02x%02x%02x" % tuple(max(0, min(255, int(c * k))) for c in (r, g, b))

    grid = {}
    for w, wk in enumerate(weeks):
        for d in wk["contributionDays"]:
            grid[(w, d["weekday"])] = d
    best = S["best"]
    p = svg_open(W, H, f"{S['total']} contributions in the last year, drawn as Machhapuchhre")
    p.append("<defs>")
    p.append(f'<linearGradient id="fade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".5"/><stop offset=".6" stop-color="#fff" stop-opacity="0"/></linearGradient>')
    p.append(f'<mask id="rm"><rect x="0" y="0" width="{W}" height="{H}" fill="url(#fade)" transform="translate(0,{O[1] + 56})"/></mask>')
    p.append(f'<radialGradient id="lakeg"><stop offset="0" stop-color="{T["lake_top"]}" stop-opacity=".45"/><stop offset="1" stop-color="{T["lake_top"]}" stop-opacity="0"/></radialGradient>')
    p.append(f'<linearGradient id="bar" x1="0" x2="1"><stop offset="0" stop-color="#2a8d7a"/><stop offset=".7" stop-color="#68c3d4"/><stop offset="1" stop-color="#f6a22d"/></linearGradient>')
    p.append("</defs>")
    p.append(f'<clipPath id="frame"><rect width="{W}" height="{H}" rx="16"/></clipPath>')
    p.append(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="16" fill="{T["bg_contrib"]}" stroke="{T["card_line"]}"/>')
    p.append('<g clip-path="url(#frame)">')
    if T["stars"]:
        p += stars(random.Random(9), 70, W, 260)

    cells = ['<g id="mtn">']
    flag_at = None
    for w in range(nW - 1, -1, -1):
        dl = (nW - 1 - w) * 0.035
        col = [f'<g opacity="0"><animate attributeName="opacity" from="0" to="1" begin="{dl:.2f}s" dur=".6s" fill="freeze"/>'
               f'<animateTransform attributeName="transform" type="translate" from="0 -14" to="0 0" begin="{dl:.2f}s" dur=".6s" fill="freeze"/>']
        tbase = sample(xs, hs, 0.04 + 0.92 * w / max(1, nW - 1))
        for d in range(7):
            day = grid.get((w, d))
            frac = tbase ** 1.9 * ridge[d]
            hb = 8 + 300 * frac
            zone = 0 if frac < 0.28 else 1 if frac < 0.5 else 2 if frac < 0.72 else 3
            base_c = T["t_face"][zone]
            col += prism(corner, w, d, 0, hb, cell, base_c, shade)
            if day and day["contributionCount"] > 0:
                lv = LEVEL.get(day["contributionLevel"], 1) or 1
                hs_ = 3 + 3.5 * lv + min(day["contributionCount"], 40) * 0.3
                col += prism(corner, w, d, hb, hb + hs_, cell, T["snow"][lv - 1], shade)
                if day["date"] == best["date"]:
                    flag_at = corner(w + cell / 2, d + cell / 2, hb + hs_)
        col.append("</g>")
        cells += col
    cells.append("</g>")
    p += cells
    # reflection in Phewa
    ly = O[1] + 56
    p.append(f'<ellipse cx="640" cy="{ly + 34}" rx="560" ry="46" fill="url(#lakeg)"/>')
    for i in range(6):
        y = ly + 14 + i * 9
        p.append(f'<line x1="{170 + i * 37}" y1="{y}" x2="{560 + i * 61}" y2="{y}" stroke="{T["card_sub"]}" stroke-opacity=".18" stroke-dasharray="40 14 90 22"><animate attributeName="stroke-dashoffset" values="0;166" dur="{6 + i}s" repeatCount="indefinite"/></line>')
    p.append("</g>")
    if flag_at:
        fx, fy = flag_at
        p.append(f'<line x1="{fx:.1f}" y1="{fy:.1f}" x2="{fx:.1f}" y2="{fy - 30:.1f}" stroke="{T["card_ink"]}" stroke-width="1.4"/>')
        p += prayer_flags(fx, fy - 30, fx + 48, fy - 22, 5, 6, 1, 7)

    # stats: trek log
    pct = min(100, S["total"] / SUMMIT_M * 100)
    p.append(f'<g font-family="{SANS}">')
    p.append(f'<text x="38" y="48" font-family="{MONO}" font-size="11" letter-spacing="2" fill="{T["card_sub"]}">TREK LOG · {fmt_date(S["first"]).upper()} → {fmt_date(S["last"]).upper()}</text>')
    p.append(f'<text x="36" y="98" font-size="44" font-weight="700" fill="{T["card_ink"]}">{S["total"]:,}<tspan font-size="18" font-weight="500" fill="{T["card_sub"]}"> m climbed</tspan></text>')
    p.append(f'<text x="38" y="122" font-size="13" fill="{T["card_sub"]}">1 contribution = 1 metre. {pct:.1f}% of the way to 6,993 m.</text>')
    p.append(f'<rect x="38" y="134" width="330" height="8" rx="4" fill="{T["card_line"]}"/>')
    p.append(f'<rect x="38" y="134" width="{max(8, 330 * pct / 100):.0f}" height="8" rx="4" fill="url(#bar)"/>')
    rows = [("on trail", f"{S['active']}d"), ("longest", f"{S['longest']}d"), ("streak", f"{S['current']}d"),
            ("best day", f"{best['contributionCount']}")]
    for i, (k, v) in enumerate(rows):
        x = 38 + i * 88
        p.append(f'<text x="{x}" y="176" font-family="{MONO}" font-size="10" letter-spacing="1.2" fill="{T["card_sub"]}">{k.upper()}</text>')
        p.append(f'<text x="{x}" y="198" font-size="18" font-weight="700" fill="{T["card_ink"]}">{v}</text>')
    # pack weight (languages)
    p.append(f'<text x="38" y="234" font-family="{MONO}" font-size="10" letter-spacing="1.2" fill="{T["card_sub"]}">PACK WEIGHT · PUBLIC REPOS</text>')
    x = 38
    for n, c, f in S["langs"]:
        w = 330 * f
        p.append(f'<rect x="{x:.1f}" y="244" width="{max(1, w - 2):.1f}" height="8" rx="2" fill="{c}"/>')
        x += w
    for i, (n, c, f) in enumerate(S["langs"]):
        lx, lyy = 38 + (i % 3) * 112, 272 + (i // 3) * 18
        p.append(f'<circle cx="{lx + 4}" cy="{lyy - 4}" r="4" fill="{c}"/><text x="{lx + 13}" y="{lyy}" font-size="12" fill="{T["card_ink"]}">{esc(n)} <tspan fill="{T["card_sub"]}">{f * 100:.0f}%</tspan></text>')
    p.append("</g>")
    # legend
    lx = W - 300
    p.append(f'<g font-family="{MONO}" font-size="10.5" fill="{T["card_sub"]}"><text x="{lx}" y="{H - 28}">light snow</text>')
    for i, c in enumerate(T["snow"]):
        p.append(f'<rect x="{lx + 68 + i * 22}" y="{H - 38}" width="16" height="12" rx="2" fill="{c}"/>')
    p.append(f'<text x="{lx + 160}" y="{H - 28}">deep snow</text></g>')
    p.append(f'<text x="38" y="{H - 28}" font-family="{MONO}" font-size="10.5" fill="{T["card_sub"]}">ridge traced from the Selly Nepal himal mark · updated {datetime.now(NPT).strftime("%d %b %Y, %H:%M").lstrip("0")} NPT</text>')
    write(f"fishtail-{theme_name}.svg", p)


def fmt_date(s):
    try:
        return datetime.strptime(s, "%Y-%m-%d").strftime("%d %b %Y").lstrip("0")
    except ValueError:
        return s


def prism(corner, w, d, z0, z1, s, color, shade):
    """top + front + left faces of one block from height z0 to z1"""
    a0, b0, c0, d0 = corner(w, d, z0), corner(w + s, d, z0), corner(w + s, d + s, z0), corner(w, d + s, z0)
    a1, b1, c1, d1 = corner(w, d, z1), corner(w + s, d, z1), corner(w + s, d + s, z1), corner(w, d + s, z1)
    return [
        f'<polygon points="{pts([d1, c1, c0, d0])}" fill="{shade(color, .78)}"/>',
        f'<polygon points="{pts([a1, d1, d0, a0])}" fill="{shade(color, .6)}"/>',
        f'<polygon points="{pts([a1, b1, c1, d1])}" fill="{color}"/>',
    ]


# ---------------------------------------------------------------- main
def main(argv):
    cmd = argv[1] if len(argv) > 1 else "static"
    if cmd == "static":
        for t in THEMES:
            hero(t)
            route(t)
            pack(t)
    elif cmd == "contrib":
        if "--demo" in argv:
            user = demo_user()
        else:
            token = os.environ.get("GITHUB_TOKEN")
            login = os.environ.get("USERNAME")
            if not token or not login:
                raise SystemExit("set GITHUB_TOKEN and USERNAME (or pass --demo)")
            user = fetch(login, token)
        for t in THEMES:
            contrib(t, user)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
