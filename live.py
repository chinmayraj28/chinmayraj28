"""Live inputs for the skyline: a year of public contributions and London's weather."""
import json, re, urllib.request
from concurrent.futures import ThreadPoolExecutor

USER = "chinmayraj28"
PLACE = "?latitude=51.5074&longitude=-0.1278&timezone=UTC&current="
FORECAST = ("https://api.open-meteo.com/v1/forecast" + PLACE +
            "weather_code,cloud_cover,cloud_cover_low,cloud_cover_mid,cloud_cover_high,visibility,precipitation,wind_speed_10m")
AIR = "https://air-quality-api.open-meteo.com/v1/air-quality" + PLACE + "aerosol_optical_depth"


def get(url, timeout=6):
    request = urllib.request.Request(url, headers={"User-Agent": "london-skyline"})
    with urllib.request.urlopen(request, timeout=timeout) as reply:
        return reply.read().decode()


def contributions():
    """[date, count] for each day, read from the public contribution calendar."""
    page = get(f"https://github.com/users/{USER}/contributions")
    dates = {}
    for cell in re.findall(r"<td[^>]*data-date=[^>]*>", page):
        dates[re.search(r'\bid="([^"]+)"', cell)[1]] = re.search(r'data-date="([\d-]+)"', cell)[1]
    tips = re.findall(r'<tool-tip[^>]*\bfor="([^"]+)"[^>]*>\s*([\d,]+|No) contribution', page)
    days = sorted([dates[i], 0 if n == "No" else int(n.replace(",", ""))] for i, n in tips if i in dates)
    if len(days) < 360 or len(days) != len(dates):
        raise ValueError(f"contribution calendar not understood: {len(dates)} days, {len(days)} counts")
    return days


def collect():
    """Everything at once. Raises if commits or weather are unavailable; haze is optional."""
    with ThreadPoolExecutor(3) as pool:
        days, sky, air = pool.submit(contributions), pool.submit(get, FORECAST), pool.submit(get, AIR)
        try: haze = json.loads(air.result())["current"]["aerosol_optical_depth"]
        except Exception: haze = None
        return {"days": days.result(), "weather": json.loads(sky.result())["current"], "haze": haze}
