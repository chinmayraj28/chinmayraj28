"""Draw a calm London skyline as an SVG. Standard library only.

Sky:       real sun, moon and moon phase over London at the given time.
Buildings: one per week of the last year, oldest on the left. Busier weeks stand taller.
Windows:   one lit window per contribution (several per window only if a week exceeds 190).
Crane:     the current week is still being built. Its lamp is on if there was work today or yesterday.
Landmarks, far blocks, river and boat are scenery.

Usage: london.py contrib.json out.svg [ISO time in UTC]
"""
import json, math, random, sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

W, H, LAT, LON = 1280, 560, 51.5074, -0.1278
BANK = 474           # waterline
SUN_R = 25
sin, cos, pi, rad, deg = math.sin, math.cos, math.pi, math.radians, math.degrees


def bodies(t):
    """Apparent altitude/azimuth of sun (about 0.02 degrees) and moon (about 1 degree), plus moon phase 0..1."""
    d = (t - datetime(2000, 1, 1, 12, tzinfo=timezone.utc)).total_seconds() / 86400
    g = rad(357.529 + 0.98560028 * d)
    sun_lon = 280.459 + 0.98564736 * d + 1.915 * sin(g) + 0.020 * sin(2 * g)
    m = rad(134.963 + 13.064993 * d)
    moon_lon = 218.316 + 13.176396 * d + 6.289 * sin(m)
    moon_lat = 5.128 * sin(rad(93.272 + 13.229350 * d))

    def altaz(lon, lat):
        e, l, b = rad(23.439), rad(lon), rad(lat)
        ra = math.atan2(sin(l) * cos(e) - math.tan(b) * sin(e), cos(l))
        dec = math.asin(sin(b) * cos(e) + cos(b) * sin(e) * sin(l))
        ha = rad((280.46062 + 360.98564737 * d + LON) % 360) - ra
        p = rad(LAT)
        alt = math.asin(sin(p) * sin(dec) + cos(p) * cos(dec) * cos(ha))
        az = math.atan2(-sin(ha) * cos(dec), sin(dec) * cos(p) - cos(dec) * sin(p) * cos(ha))
        return deg(alt), deg(az) % 360

    s_alt, s_az = altaz(sun_lon, 0)
    m_alt, m_az = altaz(moon_lon, moon_lat)
    m_alt -= .95 * cos(rad(m_alt))                    # the moon is close enough for parallax
    return (s_alt + refraction(s_alt), s_az), (m_alt + refraction(m_alt), m_az), ((moon_lon - sun_lon) % 360) / 360


def refraction(alt):
    """Degrees the atmosphere lifts a body; about half a degree at the horizon."""
    h = max(alt, -2)
    lift = 1.02 / math.tan(rad(h + 10.3 / (h + 5.11))) / 60
    return lift * max(0, 1 - max(0, -2 - alt) / 3)


# sun altitude: sky top, sky middle, horizon glow, nearest hill
SKY = [(-16, "#0b1026", "#16203f", "#2b3a5e", "#070b18"),
       (-8, "#141b3c", "#353a68", "#7a6488", "#0b1022"),
       (-2, "#2c3765", "#8a6c8f", "#eba98b", "#141730"),
       (4, "#5b7ba6", "#d3b3ae", "#f8d3a4", "#22304a"),
       (14, "#7fa9c9", "#bcd3dc", "#f0e6d4", "#2a4a56"),
       (45, "#6ea6d0", "#b0d3e4", "#e6f0ee", "#27505a")]


def mix(a, b, k):
    pa, pb = (tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in (a, b))
    return "#" + "".join(f"{round(x + (y - x) * k):02x}" for x, y in zip(pa, pb))


def palette(alt):
    if alt <= SKY[0][0]: return SKY[0][1:]
    for lo, hi in zip(SKY, SKY[1:]):
        if alt <= hi[0]:
            k = (alt - lo[0]) / (hi[0] - lo[0])
            return tuple(mix(a, b, k) for a, b in zip(lo[1:], hi[1:]))
    return SKY[-1][1:]


def load(path):
    cal = json.load(open(path))["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return [(d["date"], d["contributionCount"]) for w in cal["weeks"] for d in w["contributionDays"]]


def place(alt, az):
    """Compass direction runs left to right, 45 to 315 degrees, so the midsummer sun stays in frame.

    The sun's top edge meets the rooftops exactly at sunrise and sunset. Height is
    stretched near the horizon so the low winter sun still clears the buildings.
    """
    a = alt + .27
    rise = 238 * math.log1p(a / 15) if a > 0 else a * 238 / 15
    return (az - 45) / 270 * W, 440 + SUN_R - rise


def weeks_of(days):
    out = []
    for date, n in days:
        if not out or datetime.fromisoformat(date).weekday() == 6:
            out.append([date, 0])
        out[-1][1] += n
    return out[-53:]


def landmarks(c, line, glass, night, local):
    """Silhouettes, east to west, because the view faces south like the sun's path."""
    warm = mix(c, "#ffdc9a", .25 + .65 * night)
    thin = f'fill="none" stroke="{line}"'
    g = lambda x, body: f'<g transform="translate({x} {BANK})">{body}</g>'
    o = []
    o.append(g(92, f'<path fill="{c}" d="M-22 0C-24-70-29-130-35-186Q0-212 35-186C29-130 24-70 22 0Z"/><path {thin} d="M-12 0C-13-70-16-130-19-194M0 0V-199M12 0C13-70 16-130 19-194"/>'))
    o.append(g(178, f'<path fill="{c}" d="M-21 0C-36-70-32-158 0-206C32-158 36-70 21 0Z"/><path {thin} d="M-29-62Q10-110 13-186M29-62Q-10-110-13-186M-22-8Q24-60 28-124M22-8Q-24-60-28-124"/>'))
    o.append(g(252, f'<path fill="{c}" d="M-26 0V-262L-12-270H16L26-258V0Z"/><path {thin} d="M-9 0V-269M9 0V-270"/>'))
    o.append(g(322, f'<path fill="{c}" d="M-30 0V-236H-20L32 0Z"/><path {thin} d="M-30-60H19M-30-120H5M-30-180H-8"/>'))
    o.append(g(452, f'<path fill="{c}" d="M-40 0L-7-306L-4-330L0-310L3-338L8-302L40 0Z"/><path {thin} d="M-14 0L0-310M16 0L3-318"/>'))
    o.append(g(632, f'<path fill="{c}" d="M-66 0V-58H-30V-74H-26V-104H26V-74H30V-58H66V0Z"/><path fill="{c}" d="M-28-102C-28-134-14-148-4-152V-168H-1V-182H1V-168H4V-152C14-148 28-134 28-102Z"/><path fill="{c}" d="M-66-56V-88L-58-104L-50-88V-56ZM50-56V-88L58-104L66-88V-56Z"/><path {thin} d="M-20-76V-102M-10-76V-102M0-76V-102M10-76V-102M20-76V-102"/>'))
    o.append(g(772, f'<path fill="{c}" d="M-7 0V-150H-13V-196H-9V-222H-4V-238H-1V-276H1V-238H4V-222H9V-196H13V-150H7V0Z"/><path {thin} d="M-13-160H13M-13-170H13M-13-180H13"/>'))
    spokes = "".join(f"M0 0L{86 * cos(a):.1f} {86 * sin(a):.1f}" for a in (k * pi / 16 for k in range(32)))
    pods = "".join(f'<circle cx="{91 * cos(a):.1f}" cy="{91 * sin(a):.1f}" r="2.6"/>' for a in (k * pi / 16 for k in range(32)))
    o.append(g(1012, f'<path fill="none" stroke="{c}" stroke-width="5" d="M-34 0L0-118L34 0"/><g transform="translate(0 -118)"><g class="eye"><path stroke="{c}" stroke-width=".7" d="{spokes}"/><circle r="86" fill="none" stroke="{c}" stroke-width="3.5"/><g fill="{mix(c, glass, .5 * night)}">{pods}</g></g><circle r="6" fill="{c}"/></g>'))
    hh, mm = (local.hour % 12 + local.minute / 60) * pi / 6, local.minute * pi / 30
    hand = lambda a, r: f"M0 0L{r * sin(a):.1f} {-r * cos(a):.1f}"
    o.append(g(1142, f'<path fill="{c}" d="M-12 0V-150H-15V-184H-12L-7-206H-8V-214H-5L0-244L5-214H8V-206H7L12-184H15V-150H12V0Z"/><path {thin} d="M-5 0V-148M5 0V-148"/>'
                   f'<g transform="translate(0 -167)"><circle r="10" fill="{warm}"/><path stroke="{c}" stroke-width="1.4" stroke-linecap="round" d="{hand(hh, 5)}{hand(mm, 8)}"/></g>'))
    for x, y in ((455, 338), (772, 276)):
        o.append(f'<circle class="b" cx="{x}" cy="{BANK - y}" r="2" fill="#ff5a4d" opacity="{.35 + .65 * night:.2f}"/>')
    return "".join(o)


def scene(days, t):
    (s_alt, s_az), (m_alt, m_az), phase = bodies(t)
    top, mid, glow, near = palette(s_alt)
    night = max(0, min(1, (-s_alt - 3) / 9))
    day = max(0, min(1, (s_alt + 1) / 9))
    dusk = max(0, min(1, (6 - s_alt) / 8))            # windows come on as the sun gets low
    near = mix(near, "#3a5068", day)
    glow = mix(glow, "#6b5a68", .35 * night)          # city light on the horizon
    glass = mix("#dcebf2", "#ffd58a", dusk)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="The London skyline under its current sky. Each building is a week of the last year and each lit window is a commit">']
    o.append('<style>@keyframes tw{50%{opacity:.25}}@keyframes bl{0%,60%,100%{opacity:.15}30%{opacity:1}}@keyframes dr{from{transform:translateX(-60px)}to{transform:translateX(60px)}}'
             '@keyframes ro{to{transform:rotate(360deg)}}@keyframes sh{from{transform:translateX(-14px)}to{transform:translateX(14px)}}@keyframes bo{from{transform:translateX(-120px)}to{transform:translateX(1400px)}}'
             '.s{animation:tw 6s ease-in-out infinite}.w{animation:tw 14s ease-in-out infinite}.b{animation:bl 5s ease-in-out infinite}.c{animation:dr 60s ease-in-out infinite alternate}'
             '.eye{animation:ro 300s linear infinite}.h{animation:sh 9s ease-in-out infinite alternate}.boat{animation:bo 260s linear -90s infinite}'
             '@media(prefers-reduced-motion:reduce){*{animation:none!important}.boat{transform:translateX(420px)}}</style><defs>')
    o.append(f'<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{top}"/><stop offset=".45" stop-color="{mid}"/><stop offset=".84" stop-color="{glow}"/></linearGradient>')
    halo = "#fff3d6" if s_alt > 8 else "#ffc98f"
    o.append(f'<radialGradient id="halo"><stop offset="0" stop-color="{halo}" stop-opacity=".75"/><stop offset=".35" stop-color="{halo}" stop-opacity=".25"/><stop offset="1" stop-color="{halo}" stop-opacity="0"/></radialGradient>')
    o.append('<radialGradient id="mh"><stop offset="0" stop-color="#dfe6ff" stop-opacity=".3"/><stop offset=".5" stop-color="#dfe6ff" stop-opacity=".08"/><stop offset="1" stop-color="#dfe6ff" stop-opacity="0"/></radialGradient>')
    cloud = mix(glow, "#ffffff", .35 * (1 - night))
    o.append(f'<radialGradient id="cl"><stop offset="0" stop-color="{cloud}" stop-opacity="{.5 - .3 * night:.2f}"/><stop offset="1" stop-color="{cloud}" stop-opacity="0"/></radialGradient>')
    o.append(f'<linearGradient id="haze" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{glow}" stop-opacity="0"/><stop offset="1" stop-color="{glow}" stop-opacity=".6"/></linearGradient>')
    water = mix(near, glow, .22)
    o.append(f'<linearGradient id="riv" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{mix(water, glow, .35)}"/><stop offset="1" stop-color="{mix(water, near, .6)}"/></linearGradient>')
    o.append(f'<clipPath id="frame"><rect width="{W}" height="{H}" rx="20"/></clipPath><clipPath id="rc"><rect y="{BANK}" width="{W}" height="{H - BANK}"/></clipPath></defs>')
    o.append(f'<g clip-path="url(#frame)"><rect width="{W}" height="{H}" fill="url(#sky)"/>')

    if night > 0:
        rng = random.Random(28)
        o.append(f'<g fill="#fff" opacity="{night * .8:.2f}">')
        for i in range(90):
            x, y, r = rng.uniform(0, W), rng.uniform(0, 1) ** 1.5 * 300, rng.choice([.6, .7, .9, 1.2])
            tw = f' class="s" style="animation-delay:-{rng.uniform(0, 6):.1f}s"' if i % 4 == 0 else ""
            o.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r}" opacity="{rng.uniform(.3, .9):.2f}"{tw}/>')
        o.append('</g>')
    if s_alt > -7:
        x, y = place(s_alt, s_az)
        o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{300 if s_alt < 8 else 210}" fill="url(#halo)"/><circle cx="{x:.1f}" cy="{y:.1f}" r="{SUN_R}" fill="{"#fffaf0" if s_alt > 8 else "#ffe9c9"}"/>')
    if m_alt > 0:
        x, y = place(m_alt, m_az)
        r, k, waxing = 19, cos(2 * pi * phase), phase < .5
        lit = f'M0 {-r}A{r} {r} 0 0 {int(waxing)} 0 {r}A{abs(k) * r:.2f} {r} 0 0 {int((k > 0) != waxing)} 0 {-r}Z'
        o.append(f'<g transform="translate({x:.0f} {y:.0f})" opacity="{.45 + .55 * night:.2f}"><circle r="{120 * night:.0f}" fill="url(#mh)"/><path d="{lit}" fill="#f6f3e6"/></g>')
    for i, (x, y, rx, ry) in enumerate([(260, 110, 300, 24), (820, 70, 360, 20), (1060, 180, 280, 22)]):
        o.append(f'<ellipse class="c" style="animation-delay:-{i * 23}s" cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="url(#cl)"/>')

    # far blocks: scenery only
    o.append('<g id="town">')
    for layer, (tone, low, high) in enumerate([(.2, 34, 74), (.38, 24, 54)]):
        rng, x, d = random.Random(layer + 3), -10, f"M-10 {BANK}"
        while x < W + 10:
            w, h = rng.randint(16, 44), rng.randint(low, high)
            d += f"V{BANK - h}h{w}"
            x += w
        o.append(f'<path d="{d}V{BANK}Z" fill="{mix(glow, near, tone)}"/>')
    lc = mix(mix(glow, near, .6), mix(glow, "#9aa6cf", .24), night)   # city light catches them at night
    o.append(landmarks(lc, mix(lc, mix(glow, "#c3cbe6", .45 * night), .3), glass, night, t.astimezone(ZoneInfo("Europe/London"))))
    o.append(f'<rect y="{BANK - 170}" width="{W}" height="170" fill="url(#haze)"/>')

    # one building per week, one lit window per contribution
    weeks = weeks_of(days)
    per = max(1, math.ceil(max(n for _, n in weeks) / 190))
    slot, walls, dark, lit = W / len(weeks), [], [], [[], [], [], []]
    total = 0
    for i, (date, n) in enumerate(weeks):
        rng = random.Random(date)                     # a building keeps its look as it moves left
        n = math.ceil(n / per)
        rows = max(5, math.ceil(n / .7 / 4))
        h, w, x0 = rows * 5 + 9, slot + .6, i * slot
        y0 = BANK - h
        style = rng.randrange(4)
        roof = ["", f"M{x0 + 5:.1f} {y0 + 1}v-6h{w - 10:.1f}v6z", f"M{x0 + w / 2 - .7:.1f} {y0 + 1}v-16h1.4v16z", f"M{x0:.1f} {y0 + .5}l{w:.1f} 0v-8z"][style]
        last = i == len(weeks) - 1
        shade = mix(near, glow, rng.choice([0, .05, .1, .15]))
        walls.append(f'<path fill="{shade}" d="M{x0:.1f} {y0}h{w:.1f}V{BANK}h{-w:.1f}z{"" if last else roof}"/>')
        cells = [(r, c) for r in range(rows) for c in range(4)]
        on = set(rng.sample(cells, n)); total += len(on)
        for r, c in cells:
            p = f"M{x0 + 3.4 + c * 4.8:.1f} {y0 + 6 + r * 5}h2.8v2.8h-2.8z"
            if (r, c) in on: lit[rng.choice([0] * 9 + [1, 2, 3])].append(p)
            else: dark.append(p)
        if last:
            # the crane stands beside this week's building
            cx, cy, active = x0 + 4, y0 - 52, any(k for _, k in days[-2:])
            walls.append(f'<path fill="none" stroke="{near}" stroke-width="1.8" d="M{cx:.1f} {BANK}V{cy - 10}M{cx - 62:.1f} {cy}H{cx + 18:.1f}M{cx:.1f} {cy - 10}L{cx - 50:.1f} {cy}M{cx:.1f} {cy - 10}L{cx + 16:.1f} {cy}"/>'
                         f'<path stroke="{near}" d="M{cx - 44:.1f} {cy}v26"/><path fill="{near}" d="M{cx + 10:.1f} {cy}h8v7h-8zM{cx - 48:.1f} {cy + 26}h8v4h-8z"/>')
            if active: walls.append(f'<circle class="b" cx="{cx:.1f}" cy="{cy - 12}" r="2.2" fill="#ff5a4d"/>')
    o.append("".join(walls))
    o.append(f'<path d="{"".join(dark)}" fill="{mix(near, glow, .24)}"/>')
    strength = .5 + .5 * dusk
    for k, group in enumerate(lit):
        cls = f' class="w" style="animation-delay:-{k * 4.5}s"' if k else ""
        o.append(f'<g opacity="{strength:.2f}"><path{cls} d="{"".join(group)}" fill="{glass}"/></g>')
    o.append('</g>')

    # the Thames
    o.append(f'<rect y="{BANK}" width="{W}" height="{H - BANK}" fill="url(#riv)"/>')
    o.append(f'<g clip-path="url(#rc)"><g class="h"><use href="#town" transform="translate(0 {BANK + BANK * .62:.1f}) scale(1 -.62)" opacity=".34"/></g>')
    rng = random.Random(11)
    for k in range(3):
        d = "".join(f"M{rng.uniform(-20, W):.0f} {BANK + 8 + rng.uniform(0, 1) ** .8 * 74:.0f}h{rng.randint(18, 90)}" for _ in range(22))
        o.append(f'<path class="h" style="animation-delay:-{k * 5}s" d="{d}" stroke="{mix(glow, "#ffffff", .25 * day)}" stroke-width="1.1" stroke-linecap="round" opacity="{.16 + .12 * day:.2f}"/>')
    o.append('</g>')
    o.append(f'<rect y="{BANK - 2}" width="{W}" height="4" fill="{mix(near, "#000000", .25)}"/>')
    hull = mix(near, "#000000", .35)
    o.append(f'<g class="boat"><path fill="{hull}" d="M0 522h66l-7 10H7zM12 522v-8h36v8zM18 514v-5h14v5z"/><path fill="{glass}" d="M16 516h4v3h-4zM23 516h4v3h-4zM30 516h4v3h-4zM37 516h4v3h-4z"/></g>')
    o.append('</g></svg>')
    return "".join(o), total, per


if __name__ == "__main__":
    when = datetime.fromisoformat(sys.argv[3]).replace(tzinfo=timezone.utc) if len(sys.argv) > 3 else datetime.now(timezone.utc)
    days = load(sys.argv[1])
    svg, total, per = scene(days, when)
    open(sys.argv[2], "w").write(svg)
    print(sys.argv[2], len(svg) // 1024, "KB | lit windows", total, "| commits", sum(n for _, n in days), "| per window", per)
