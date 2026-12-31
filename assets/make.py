#!/usr/bin/env python3
"""Draws the README's planets out of text characters. Python standard library only.
  python3 assets/make.py           redraw from assets/src/year.json
  python3 assets/make.py --fetch   first read the public contribution calendar
Hero: one ring per week, oldest inside, last full week outside. The date picks the planet."""
import base64, datetime, html, json, math, random, re, sys, urllib.request
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).parent
SRC, USER = HERE / "src", "WO0O0O"
SPACE, WHITE, DIM = "#070716", "#f4f3ff", "#a5a6cf"
CW, CH = 6.4, 11          # one character cell; the font's letters are 0.6 em wide
SKIP = int(sys.argv[sys.argv.index("--ahead") + 1]) if "--ahead" in sys.argv else 0   # preview a later week
RAMP = " .:-=+*#%@"
# name, land or band colour, second colour, ring colour
WORLDS = [("gas giant", "#ffb070", "#ff6f91", "#c9b6ff"), ("ocean world", "#4fc3ff", "#7dffb2", "#b9c8ff"),
          ("lava world", "#a65a78", "#ff7a3d", "#ffc9a8"), ("ice world", "#a8ecff", "#ffffff", "#8fb4ff"),
          ("desert world", "#ffcf70", "#e58a4e", "#e6c9ff"), ("storm world", "#b58cff", "#5ff0e0", "#ff9fd0")]


def parse(page):
    """The calendar page to weekly totals. Stops on anything unexpected, so a changed page never gets published."""
    days = {}
    for td in re.findall(r"<td[^>]*data-date[^>]*>", page):
        days[re.search(r'id="([^"]+)"', td)[1]] = datetime.date.fromisoformat(re.search(r'data-date="([^"]+)"', td)[1])
    counts = {}
    for ident, said in re.findall(r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]*)<', page):
        if ident in days:
            n = re.match(r"\s*(No|[\d,]+) contributions? on ", said)
            if not n:
                raise ValueError(f"unknown tooltip: {said[:60]!r}")
            counts[ident] = 0 if n[1] == "No" else int(n[1].replace(",", ""))
    dates = sorted(days.values())
    if counts.keys() != days.keys() or len(days) < 358 or (dates[-1] - dates[0]).days != len(days) - 1:
        raise ValueError(f"{len(days)} days but {len(counts)} counts, or days are missing")
    said = re.search(r"([\d,]+)\s+contributions?\s+in the last year", page)
    if not sum(counts.values()) or not said or int(said[1].replace(",", "")) != sum(counts.values()):
        raise ValueError("the days do not add up to the total on the page")
    weeks = {}
    for ident, day in days.items():
        weeks.setdefault((day.toordinal()) // 7, []).append((day.isoformat(), counts[ident]))   # Sunday to Saturday
    return [{"date": min(w)[0], "end": max(w)[0], "n": sum(n for _, n in w)} for _, w in sorted(weeks.items())]


def fetch():
    page = urllib.request.urlopen(f"https://github.com/users/{USER}/contributions", timeout=30).read().decode()
    weeks = parse(page)
    (SRC / "year.json").write_text(json.dumps({"total": sum(w["n"] for w in weeks), "weeks": weeks}))


def b64(p):
    return base64.b64encode(p.read_bytes()).decode()


@lru_cache(None)
def lattice(x, y, z, seed):
    h = (x * 374761393 + y * 668265263 + z * 2147483647 + seed * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1103515245) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535


def noise(x, y, z, seed):
    a, b, c = math.floor(x), math.floor(y), math.floor(z)
    u, v, w = (t * t * (3 - 2 * t) for t in (x - a, y - b, z - c))
    mix = lambda p, q, t: p + (q - p) * t
    face = lambda k: mix(mix(lattice(a, b, k, seed), lattice(a + 1, b, k, seed), u),
                         mix(lattice(a, b + 1, k, seed), lattice(a + 1, b + 1, k, seed), u), v)
    return mix(face(c), face(c + 1), w)


def surface(kind, x, y, z, seed):
    """Brightness from 0 to 1, and which of the planet's two colours."""
    n = .65 * noise(x * 2.2 + 9, y * 2.2 + 9, z * 2.2 + 9, seed) + .35 * noise(x * 5 + 9, y * 5 + 9, z * 5 + 9, seed)
    if kind in ("gas giant", "storm world"):
        band = .5 + .5 * math.sin(y * 11 + n * (4 if kind == "gas giant" else 9))
        return .35 + .65 * band, int(band > .55)
    if kind == "ocean world":
        return (1, 1) if n > .54 or abs(y) > .9 else (.45, 0)
    if kind == "lava world":
        crack = abs(n - .5) < .045
        return (1, 1) if crack else (.35, 0)
    if kind == "ice world":
        return .55 + .45 * n, int(n > .52 or abs(y) > .75)
    dune = .5 + .5 * math.sin(y * 16 + n * 12)
    return .45 + .55 * dune, int(dune > .6)


def planet(kind, cx, cy, r, turn, seed):
    """Yields (column, row, character, colour) for a lit, tilted, turning ball."""
    c, s, tilt = math.cos(turn), math.sin(turn), .38
    for row in range(int((cy - r) // CH), int((cy + r) // CH) + 1):
        for col in range(int((cx - r) // CW), int((cx + r) // CW) + 1):
            x, y = ((col + .5) * CW - cx) / r, ((row + .5) * CH - cy) / r
            if x * x + y * y > 1:
                continue
            z = math.sqrt(1 - x * x - y * y)
            light = max(0, -.55 * x - .45 * y + .70 * z)
            a, b = x * math.cos(tilt) + y * math.sin(tilt), -x * math.sin(tilt) + y * math.cos(tilt)
            tone, colour = surface(kind, a * c + z * s, b, -a * s + z * c, seed)
            level = light ** .8 * tone
            yield col, row, RAMP[max(1, min(9, round(level * 10)))], colour


def rings(weeks, cx, cy, inner, outer, body, turn):
    """Yields ring characters. Layer 2 is a quiet week, 3 a busy one, 4 the newest."""
    roll, flat = -.36, .22
    peak = max(w["n"] for w in weeks)
    for row in range(int(640 // CH) + 1):
        for col in range(int(1280 // CW)):
            x, y = (col + .5) * CW - cx, (row + .5) * CH - cy
            u, v = x * math.cos(roll) + y * math.sin(roll), (-x * math.sin(roll) + y * math.cos(roll)) / flat
            i = int((math.hypot(u, v) - inner) / (outer - inner) * len(weeks) // 1)
            if not 0 <= i < len(weeks) or not weeks[i]["n"] or (v < 0 and math.hypot(x, y) < body + 14):
                continue
            grain = .5 + .5 * math.sin(math.atan2(v, u) * 24 + i * 2.4 - turn)
            level = .16 + .62 * math.sqrt(weeks[i]["n"] / peak) + .16 * grain
            yield col, row, RAMP[min(9, int(level * 10))], 4 if i == len(weeks) - 1 else 3 if level > .46 else 2


def layers(cells, colours):
    """Cells to SVG text, one element per colour, one line per row."""
    grid = {}
    for col, row, char, colour in cells:      # later cells win, so draw the planet between the ring's halves
        grid[col, row] = (char, colour)
    out = ""
    for k, fill in enumerate(colours):
        lines = {}
        for (col, row), (char, colour) in grid.items():
            if colour == k:
                lines.setdefault(row, {})[col] = char
        spans = ""
        for row, chars in sorted(lines.items()):
            first = min(chars)
            line = "".join(chars.get(c, " ") for c in range(first, max(chars) + 1))
            spans += f'<tspan x="{first * CW:.1f}" y="{(row + .8) * CH:.1f}">{html.escape(line)}</tspan>'
        out += f'<text class="a" fill="{fill}">{spans}</text>' if spans else ""
    return out


def fade(colour):
    parts = [(int(colour[i:i + 2], 16), int(SPACE[i:i + 2], 16)) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(a * .5 + b * .5):02x}" for a, b in parts)


def film(frames, seconds):
    n = len(frames)
    css = (f".f{{visibility:hidden;animation:f {seconds}s step-end infinite}}.f0{{visibility:visible}}"
           f"@keyframes f{{0%{{visibility:visible}}{100 / n:.4f}%,100%{{visibility:hidden}}}}"
           "@media (prefers-reduced-motion:reduce){.f,.s{animation:none}}")
    return css, "".join(f'<g class="f f{i}" style="animation-delay:{i * seconds / n:.3f}s">{f}</g>' for i, f in enumerate(frames))


def stars(w, h, count, seed):
    rnd, out = random.Random(seed), ""
    for g in range(3):
        dots = "".join(f'<tspan x="{rnd.randrange(w)}" y="{rnd.randrange(12, h)}">{rnd.choice("....++*")}</tspan>' for _ in range(count))
        out += f'<text class="a s" fill="{DIM}" style="animation-delay:-{g * 1.7}s">{dots}</text>'
    return out


def text(x, y, s, size, fill=WHITE, cls="h", width=0, extra=""):
    # textLength keeps big type the same width whichever system font a visitor has.
    fit = f'textLength="{width}" lengthAdjust="spacingAndGlyphs"' if width else ""
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" class="{cls}" {fit} {extra}>{s}</text>'


def svg(name, w, h, label, body, css):
    css = (f"@font-face{{font-family:M;src:url(data:font/woff2;base64,{b64(HERE / 'fonts/mono.woff2')}) format('woff2');font-weight:200 800}}"
           ".h{font-family:'Helvetica Neue',Helvetica,Arial,Roboto,sans-serif;font-weight:700}.m{font-family:M,monospace;font-weight:600}"
           f".a{{font:700 {CW / .6:.3f}px M,monospace;white-space:pre;font-variant-ligatures:none}}"
           ".s{animation:s 5s ease-in-out infinite}@keyframes s{50%{opacity:.25}}" + css)
    (HERE / name).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{label}">'
        f'<style>{css}</style><rect width="{w}" height="{h}" fill="{SPACE}"/>{body}</svg>\n')


def hero():
    year = json.loads((SRC / "year.json").read_text())
    weeks, total = year["weeks"], year["total"]
    start = datetime.date.fromisoformat(weeks[-1]["date"])
    seed = start.toordinal() // 7 + SKIP
    kind, one, two, ring = WORLDS[seed % len(WORLDS)]
    cx, cy, r, count, frames = 700, 345, 150, 40, []
    for i in range(count):
        turn = 2 * math.pi * i / count
        frames.append(layers([*planet(kind, cx, cy, r, turn, seed), *rings(weeks[:-1], cx, cy, 212, 604, r, turn)],
                             [one, two, fade(ring), ring, WHITE]))
    css, moving = film(frames, 8)
    body = stars(1280, 640, 45, seed) + moving
    body += text(46, 122, "Dan Wooster", 104, width=560)
    body += text(50, 176, "I build AI products and ship them.", 34, width=530)
    for i, line in enumerate((f"This week: {kind}", f"{total:,} contributions, 1 ring a week", "Outer ring: last week. Gaps: quiet")):
        body += text(1234, 540 + i * 36, line, 26, WHITE if not i else DIM, "m", extra='text-anchor="end"')
    svg("hero.svg", 1280, 640, f"Dan Wooster. I build AI products and ship them. A ringed {kind} made of text characters. Each ring is one week "
        f"of my {total:,} GitHub contributions this year.", body, css)


def card(name, title, width, status, lines, stack, world, picture, label):
    kind, one, two, _ = WORLDS[world]
    frames = [layers(planet(kind, 566, 446, 122, 2 * math.pi * i / 30, world + 5), [one, two]) for i in range(30)]
    css, moving = film(frames, 7.5)
    body = stars(1280, 460, 16, world) + moving + text(46, 68, status, 26, two, "m") + text(42, 164, title, 96, width=width)
    for i, line in enumerate(lines):
        body += text(46, 224 + i * 42, line, 33)
    body += text(46, 424, stack, 24, DIM, "m")
    body += f'<clipPath id="c"><rect x="580" y="30" width="670" height="400" rx="14"/></clipPath><g clip-path="url(#c)">{picture}</g>'
    body += f'<rect x="580" y="30" width="670" height="400" rx="14" fill="none" stroke="{WHITE}" stroke-opacity=".25" stroke-width="2"/>'
    svg(name, 1280, 460, label, body, css)


def shot(file):
    return (f'<image href="data:image/jpeg;base64,{b64(SRC / file)}" x="580" y="30" width="670" height="400" '
            'preserveAspectRatio="xMidYMin slice"/>')


def breaks():
    # pingu's own result: 28 long breaks, 7 caught, 6 done by hand, 15 missed.
    out, (_, one, two, _) = '<rect x="580" y="30" width="670" height="400" fill="#10102a"/>', WORLDS[3]
    for i in range(28):
        x, y = 622 + (i % 7) * 86, 62 + (i // 7) * 70
        fill = f'fill="{one}"' if i < 7 else f'fill="{DIM}"' if i < 13 else f'fill="none" stroke="{DIM}" stroke-opacity=".5" stroke-width="3"'
        out += f'<rect x="{x}" y="{y}" width="68" height="52" rx="6" {fill}/>'
    return (out + text(622, 392, "7 caught", 27, one, "m") + text(820, 392, "6 by hand", 27, WHITE, "m")
            + text(1040, 392, "15 missed", 27, DIM, "m"))


if __name__ == "__main__":
    if "--fetch" in sys.argv:
        fetch()
    hero()
    if "--hero" not in sys.argv:
        card("repped.svg", "Repped", 340, "LIVE, INVITE-ONLY", ["A brand offers &#163;3,000. The small", "print is worth another &#163;1,650.", "Repped spots it."],
             "Next.js, Supabase, MCP", 2, shot("repped.jpg"),
             "Repped, live and invite-only. A brand offers 3,000 pounds, the small print is worth another 1,650, and Repped spots it.")
        card("daedalus.svg", "Daedalus", 420, "FREE, OPEN SOURCE", ["Your own team of AI agents.", "They ask before they change", "anything."],
             "Python, Claude Code, Codex", 5, shot("daedalus.jpg"),
             "Daedalus, free and open source. Your own team of AI agents. They ask before they change anything.")
        card("pingu.svg", "pingu", 260, "FREE, OPEN SOURCE", ["Claude Code has a safety net", "for your long breaks. On 28", "of mine, it caught 7."],
             "Python, no dependencies", 3, breaks(),
             "pingu, free and open source. Of 28 long breaks, Claude Code's safety net caught 7, 6 were done by hand and 15 were missed.")
