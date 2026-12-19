"""Draw a calm London skyline as an SVG. Standard library only.

Sky:       real sun, moon and moon phase; colours from how sunlight scatters (sky.py);
           live cloud, haze, fog, rain and snow from Open-Meteo.com (CC BY 4.0).
Buildings: one per week of the last year, oldest on the left. Busier weeks stand taller.
Windows:   one lit window per contribution (several per window only if a week exceeds 190).
Crane:     the current week is still being built. Its lamp is on if there was work today or yesterday.
Landmarks, far blocks, river and boat are scenery.

Usage: london.py contrib.json weather.json air.json out.svg [ISO time in UTC]
"""
import json, math, random, sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from clouds import layer as cloud_layer
from sky import Sky, exposure, luma, screen

W, H, LAT, LON = 1280, 560, 51.5074, -0.1278
BANK = 474           # waterline
SUN_R = 25
PALE = .15, .85       # how far colours wash out under clear and closed skies; checked against London traffic cameras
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


def mix(a, b, k):
    pa, pb = (tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in (a, b))
    return "#" + "".join(f"{round(x + (y - x) * k):02x}" for x, y in zip(pa, pb))


def view_alt(y):
    """Degrees above the horizon that a height in the picture stands for. Inverse of place()."""
    return max(0, 15 * math.expm1((440 + SUN_R - y) / 238) - .27)


def weather(forecast, air):
    """The readings from two saved Open-Meteo replies; the haze one may be missing."""
    try: aod = json.load(open(air))["current"]["aerosol_optical_depth"]
    except (OSError, ValueError, KeyError): aod = None
    return readings(json.load(open(forecast))["current"], aod)


def readings(c, aod=None):
    """The few live readings the picture needs."""
    return {"low": c["cloud_cover_low"] / 100, "mid": c["cloud_cover_mid"] / 100, "high": c["cloud_cover_high"] / 100,
            "cover": c["cloud_cover"] / 100, "code": c["weather_code"], "wind": c["wind_speed_10m"],
            "rain": c["precipitation"], "seen": c["visibility"] if c["visibility"] is not None else 20000,
            "haze": .12 if aod is None else aod}


def air_light(sun, wx):
    """Everything about the light: sky columns, cloud colours, horizon colour."""
    s_alt, s_az = sun
    sky = Sky(s_alt, wx["haze"])
    xs = sorted({i * W / 10 for i in range(11)} | {max(0, min(W, place(s_alt, s_az)[0]))})
    ys = [0, 70, 140, 200, 255, 305, 350, 390, 420, 440]
    away = lambda x: x / W * 270 + 45 - s_az
    town = lambda alt: [(1.3e-7 + 1.6e-7 * math.exp(-alt / 14)) * k for k in (1.12, 1.0, 1.02)]   # city light at night
    clear = [[[a + b for a, b in zip(sky.radiance(view_alt(y), away(x)), town(view_alt(y)))] for y in ys] for x in xs]
    dome = [sum(col[j][k] for col in clear for j in range(len(ys))) / len(xs) / len(ys) for k in range(3)]
    base = [sum(col[-2][k] for col in clear) / len(xs) for k in range(3)]

    # height, opacity, how strongly a layer shades itself, sunlight left over by the layers above
    tops = {"low": (1000, 1, 1, (1 - .75 * wx["mid"]) * (1 - .3 * wx["high"])), "mid": (4000, .8, .5, 1 - .3 * wx["high"]), "high": (9000, .4, .1, 1)}
    cloud, up = {}, max(0, sin(rad(s_alt)))
    for name, (h, _, selfshade, open_above) in tops.items():
        direct, thick = sky.sunlight(h), wx[name] ** 1.5 * (.3 if name == "high" else 1)
        # a low sun shines along the layer, so neighbouring clouds block it
        lit = open_above * max(0, 1 - wx[name]) ** (selfshade * (.5 + .15 / (up + .06)))
        row = []
        for x in (0, W * .25, W * .5, W * .75, W):
            facing = ((1 + cos(rad(away(x)))) / 2) ** 3
            leak = luma([direct[c] * up / pi + dome[c] for c in range(3)]) * .28 * thick   # thick cloud mixes all colours to grey
            row.append([direct[c] * lit * (.05 + .13 * facing)
                        + dome[c] * .8 * (1 - thick)
                        + leak * (.96, 1, 1.07)[c]
                        + 4e-7 * (1.12, 1.0, .95)[c] for c in range(3)])
        cloud[name] = row

    clear_part = (1 - wx["low"]) * (1 - .8 * wx["mid"]) * (1 - .35 * wx["high"])
    grey = [sum(sum(row[k] for row in cloud[n]) / 5 * max(.001, wx[n]) for n in cloud) / sum(max(.001, wx[n]) for n in cloud) for k in range(3)]
    scene_white = [d * clear_part + g * (1 - clear_part) for d, g in zip(dome, grey)]
    level = luma(scene_white)
    gain = exposure(level)
    # eyes and cameras partly cancel the colour of the light; in the dark, vision turns bluish
    dark = max(0, min(1, (-4.6 - math.log10(max(level, 1e-9))) / 1.6))
    adapt = [(level / max(v, 1e-12)) ** .5 * (1 + (n - 1) * dark) for v, n in zip(scene_white, (.62, .9, 1.75))]
    pale = (PALE[0] + (PALE[1] - PALE[0]) * (1 - clear_part)) * (1 - .7 * dark)          # moist city air and cloud wash colours out

    def show(c):
        c = [v * a for v, a in zip(c, adapt)]
        return screen([v + (luma(c) - v) * pale for v in c], gain)

    horizon = [b * max(.25, clear_part) + g * (1 - max(.25, clear_part)) for b, g in zip(base, grey)]
    fog = max(0, 1 - wx["seen"] / 3000) ** .7 * .92
    horizon = [h + (g - h) * fog for h, g in zip(horizon, grey)]
    return {"fog": fog, "sky": sky, "xs": xs, "ys": ys, "cols": [[show(c) for c in col] for col in clear],
            "cloud": {n: [show(c) for c in row] for n, row in cloud.items()},
            "shade": {n: [show([v * .86 for v in c]) for c in row] for n, row in cloud.items()},
            "glow": show(horizon), "veil": show(grey), "air": show(scene_white), "opacity": {n: t[1] for n, t in tops.items()}}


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


def contrast(a, b):
    """WCAG contrast ratio between two hex colours."""
    def lum(c):
        v = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        return luma([x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in v])
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + .05) / (lo + .05)


def labels(light, wx, near, glass, local):
    """The time this was drawn, top left, the site, top centre, and the key, top right, in whichever ink reads better on this sky."""
    behind = [light["cols"][i][1] for i in (0, len(light["cols"]) // 2, -1)] if wx["low"] < .98 else []
    if max(wx["low"], wx["mid"], wx["high"]) > .05:
        behind += [c for tone in ("cloud", "shade") for n in ("low", "mid", "high") if wx[n] > .05 for c in (light[tone][n][i] for i in (0, 2, -1))]
    ink = max(("#0d1726", "#ffffff"), key=lambda c: min(contrast(c, b) for b in behind))
    worst = min(contrast(ink, b) for b in behind)
    other = "#ffffff" if ink != "#ffffff" else "#0d1726"
    # where cloud edges cross the corners, a soft patch of haze keeps the text readable
    mist = min(.62, (5.5 - worst) * .22) if worst < 5.5 else 0
    patch = (f'<radialGradient id="mist"><stop offset="0" stop-color="{other}" stop-opacity="{mist:.2f}"/><stop offset=".45" stop-color="{other}" stop-opacity="{mist * .72:.2f}"/><stop offset="1" stop-color="{other}" stop-opacity="0"/></radialGradient>'
             f'<ellipse cx="108" cy="68" rx="230" ry="120" fill="url(#mist)"/><ellipse cx="1166" cy="72" rx="200" ry="125" fill="url(#mist)"/><ellipse cx="640" cy="48" rx="220" ry="80" fill="url(#mist)"/>') if mist else ""
    wall = near if ink != "#ffffff" else mix(near, "#ffffff", .22)
    panes = "".join(f"M{x} {y}h3.4v3.4h-3.4z" for x in (4, 9.3, 14.6) for y in (5, 11, 17))
    return (patch + f'<g fill="{ink}" font-family="-apple-system,BlinkMacSystemFont,\'Segoe UI\',Helvetica,Arial,sans-serif">'
            f'<text x="34" y="72" font-size="50" font-weight="600" letter-spacing="-1">{local:%H:%M}</text>'
            f'<text x="36" y="101" font-size="22">London, {local.day} {local:%b}</text>'
            f'<text x="640" y="58" font-size="30" font-weight="600" text-anchor="middle">chinmayraj.tech</text>'
            f'<g font-size="22"><text x="1136" y="50">one week</text><text x="1136" y="82">one commit</text><text x="1136" y="114">this week</text></g></g>'
            f'<g transform="translate(1100 28)"><path fill="{wall}" d="M0 0h22v26H0z"/><path fill="{glass}" d="{panes}"/></g>'
            f'<path fill="{wall}" d="M1103 66h16v16h-16z"/><path fill="{glass}" d="M1106.5 69.5h9v9h-9z"/>'
            f'<path fill="none" stroke="{ink}" stroke-width="2" d="M1115 116V94M1098 98h25M1115 94L1102 98M1115 94L1121 98M1102 98v8"/>'), worst


def scene(days, t, wx):
    (s_alt, s_az), (m_alt, m_az), phase = bodies(t)
    light = air_light((s_alt, s_az), wx)
    glow = light["glow"]
    night = max(0, min(1, (-s_alt - 3) / 9))
    day = max(0, min(1, (s_alt + 1) / 9))
    dusk = max(0, min(1, (6 - s_alt) / 8))            # windows come on as the sun gets low
    near = mix(mix(light["air"], "#0a1020", .90), mix(light["air"], "#1b2f47", .80), day)
    clearness = lambda km: math.exp(-2.2 * km * 1000 / max(wx["seen"], 50))   # haze hides what is far
    glass = mix("#dcebf2", "#ffd58a", dusk)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="The London skyline under its current sky. Each building is a week of the last year and each lit window is a commit">']
    o.append('<style>@keyframes tw{50%{opacity:.25}}@keyframes bl{0%,60%,100%{opacity:.15}30%{opacity:1}}@keyframes dr{from{transform:translateX(-60px)}to{transform:translateX(60px)}}'
             '@keyframes ro{to{transform:rotate(360deg)}}@keyframes sh{from{transform:translateX(-14px)}to{transform:translateX(14px)}}@keyframes bo{from{transform:translateX(-120px)}to{transform:translateX(1400px)}}'
             '.s{animation:tw 6s ease-in-out infinite}.w{animation:tw 14s ease-in-out infinite}.b{animation:bl 5s ease-in-out infinite}.c{animation:dr 60s ease-in-out infinite alternate}'
             '@keyframes fa{to{transform:translateY(560px)}}.ra,.sn{animation:fa 1.5s linear infinite}.eye{animation:ro 300s linear infinite}.h{animation:sh 9s ease-in-out infinite alternate}.boat{animation:bo 260s linear -90s infinite}'
             '@media(prefers-reduced-motion:reduce){*{animation:none!important}.boat{transform:translateX(420px)}}</style><defs>')
    for i, col in enumerate(light["cols"]):
        stops = "".join(f'<stop offset="{y / 440:.3f}" stop-color="{c}"/>' for y, c in zip(light["ys"], col))
        o.append(f'<linearGradient id="k{i}" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="440">{stops}</linearGradient>')
        if i:
            o.append(f'<linearGradient id="f{i}" gradientUnits="userSpaceOnUse" x1="{light["xs"][i - 1]:.1f}" x2="{light["xs"][i]:.1f}" y1="0" y2="0"><stop offset="0" stop-color="#000"/><stop offset="1" stop-color="#fff"/></linearGradient>'
                     f'<mask id="m{i}" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}" style="mask-type:luminance" color-interpolation="sRGB"><rect width="{W}" height="{H}" fill="url(#f{i})"/></mask>')
    for tone in ("cloud", "shade"):
        for name, row in light[tone].items():
            stops = "".join(f'<stop offset="{i / 4}" stop-color="{c}"/>' for i, c in enumerate(row))
            o.append(f'<linearGradient id="{tone}-{name}" gradientUnits="userSpaceOnUse" x1="0" x2="{W}" y1="0" y2="0">{stops}</linearGradient>')
    beam = light["sky"].sunlight(0, sin(rad(max(s_alt, .2))))
    halo = "#" + "".join(f"{round(255 * (v / max(beam)) ** .45):02x}" for v in beam)     # the sun's own colour through the air
    o.append(f'<radialGradient id="halo"><stop offset="0" stop-color="{halo}" stop-opacity=".6"/><stop offset=".35" stop-color="{halo}" stop-opacity=".16"/><stop offset="1" stop-color="{halo}" stop-opacity="0"/></radialGradient>')
    o.append('<radialGradient id="mh"><stop offset="0" stop-color="#dfe6ff" stop-opacity=".3"/><stop offset=".5" stop-color="#dfe6ff" stop-opacity=".08"/><stop offset="1" stop-color="#dfe6ff" stop-opacity="0"/></radialGradient>')
    o.append(f'<linearGradient id="haze" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{glow}" stop-opacity="0"/><stop offset="1" stop-color="{glow}" stop-opacity=".6"/></linearGradient>')
    water = mix(near, glow, .22)
    o.append(f'<linearGradient id="riv" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{mix(water, glow, .35)}"/><stop offset="1" stop-color="{mix(water, near, .6)}"/></linearGradient>')
    o.append(f'<clipPath id="frame"><rect width="{W}" height="{H}" rx="20"/></clipPath><clipPath id="rc"><rect y="{BANK}" width="{W}" height="{H - BANK}"/></clipPath></defs>')
    o.append(f'<g clip-path="url(#frame)"><rect width="{W}" height="{H}" fill="url(#k0)"/>')
    for i in range(1, len(light["xs"])):
        x = light["xs"][i - 1]
        o.append(f'<rect x="{x:.1f}" width="{W - x:.1f}" height="{H}" fill="url(#k{i})" mask="url(#m{i})"/>')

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
        o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="190" fill="url(#halo)"/><circle cx="{x:.1f}" cy="{y:.1f}" r="{SUN_R}" fill="{mix(halo, "#ffffff", max(.25, min(.9, s_alt / 12)))}"/>')
    if m_alt > 0:
        x, y = place(m_alt, m_az)
        r, k, waxing = 19, cos(2 * pi * phase), phase < .5
        lit = f'M0 {-r}A{r} {r} 0 0 {int(waxing)} 0 {r}A{abs(k) * r:.2f} {r} 0 0 {int((k > 0) != waxing)} 0 {-r}Z'
        o.append(f'<g transform="translate({x:.0f} {y:.0f})" opacity="{.45 + .55 * night:.2f}"><circle r="{120 * night:.0f}" fill="url(#mh)"/><path d="{lit}" fill="#f6f3e6"/></g>')
    # clouds: each layer covers the share of sky the weather service reports for it
    for i, (name, fx, fy) in enumerate((("high", 1 / 420, 1 / 34), ("mid", 1 / 170, 1 / 58), ("low", 1 / 230, 1 / 84))):
        if wx[name] < .02: continue
        drift = t.timestamp() / 3600 * max(4, wx["wind"]) * .012 % 500
        a = light["opacity"][name]
        if wx[name] > .88: o.append(f'<rect width="{W}" height="{H}" fill="url(#cloud-{name})" opacity="{a * min(1, (wx[name] - .88) / .1):.2f}"/>')
        edges, cores = cloud_layer(min(1, wx[name]), f"{name}{t:%Y%j}", drift, fx, fy, 440)
        o.append(f'<g class="c" style="animation-delay:-{i * 23}s" fill="url(#cloud-{name})" fill-rule="evenodd">' + "".join(f'<path opacity="{a * k:.2f}" d="{d}"/>' for k, d in zip((.35, .8), edges))
                 + f'<g fill="url(#shade-{name})">' + "".join(f'<path opacity="{a * .4:.2f}" d="{d}"/>' for d in cores) + '</g></g>')
    fog = light["fog"]
    if fog > .02: o.append(f'<rect width="{W}" height="{H}" fill="{light["veil"]}" opacity="{fog:.2f}"/>')

    # far blocks: scenery only
    o.append('<g id="town">')
    for layer, (tone, low, high) in enumerate([(.2, 34, 74), (.38, 24, 54)]):
        rng, x, d = random.Random(layer + 3), -10, f"M-10 {BANK}"
        while x < W + 10:
            w, h = rng.randint(16, 44), rng.randint(low, high)
            d += f"V{BANK - h}h{w}"
            x += w
        o.append(f'<path d="{d}V{BANK}Z" fill="{mix(glow, near, tone * max(.12, clearness(3)) * 1.6)}"/>')
    lc = mix(mix(mix(glow, light["air"], .6), near, .12 + .72 * clearness(1.2)), mix(glow, "#9aa6cf", .06 + .2 * clearness(1.2)), night)   # city light catches them at night
    o.append(landmarks(lc, mix(lc, mix(glow, "#c3cbe6", .45 * night), .3), glass, night, t.astimezone(ZoneInfo("Europe/London"))))
    o.append(f'<rect y="{BANK - 170}" width="{W}" height="170" fill="url(#haze)"/>')

    near = mix(glow, near, max(.45, clearness(.25)))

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
    # rain and snow
    snow = wx["code"] in (71, 73, 75, 77, 85, 86)
    rain = wx["code"] in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82, 95, 96, 99)
    if snow or rain:
        rng, heavy = random.Random(4), min(1, .35 + wx["rain"] / 2)
        tone = mix(glow, "#ffffff", .55)
        for k in range(3):
            pts = [(rng.uniform(-40, W + 40), rng.uniform(0, H)) for _ in range(round((70 if snow else 90) * heavy))]
            if snow: d = "".join(f"M{x:.0f} {y + dy:.0f}h.01" for x, y in pts for dy in (0, -H))
            else: d = "".join(f"M{x:.0f} {y + dy:.0f}l-3 15" for x, y in pts for dy in (0, -H))
            o.append(f'<path class="{"sn" if snow else "ra"}" style="animation-delay:-{k * (5 if snow else .4)}s;animation-duration:{(15 + 3 * k) if snow else 1.3 + .25 * k}s" d="{d}" stroke="{tone}" stroke-width="{2.6 + k if snow else 1}" stroke-linecap="round" opacity="{.75 if snow else .38}"/>')
    text, scene.contrast = labels(light, wx, near, glass, t.astimezone(ZoneInfo("Europe/London")))
    o.append(text)
    o.append('</g></svg>')
    return "".join(o), total, per


if __name__ == "__main__":
    when = datetime.fromisoformat(sys.argv[5]).replace(tzinfo=timezone.utc) if len(sys.argv) > 5 else datetime.now(timezone.utc)
    days, wx = load(sys.argv[1]), weather(sys.argv[2], sys.argv[3])
    svg, total, per = scene(days, when, wx)
    open(sys.argv[4], "w").write(svg)
    print(sys.argv[4], len(svg) // 1024, "KB | lit windows", total, "| commits", sum(n for _, n in days), "| per window", per, "|", wx)
