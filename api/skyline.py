"""Draw London as it is right now, every time the picture is requested."""
import json, os, sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from live import collect, get
from london import readings, scene

CALM = {"weather_code": 0, "cloud_cover": 0, "cloud_cover_low": 0, "cloud_cover_mid": 0, "cloud_cover_high": 0,
        "visibility": 20000, "precipitation": 0, "wind_speed_10m": 8}
last_good = None


def inputs():
    """Shared data, else fetched directly, else the last good copy, else saved commits under a clear sky."""
    global last_good
    site = os.environ.get("VERCEL_PROJECT_PRODUCTION_URL")
    for source in ([lambda: json.loads(get(f"https://{site}/api/data", 5))] if site else []) + [collect]:
        try:
            last_good = source()
            return last_good, "live"
        except Exception as error:
            print("source failed:", repr(error), file=sys.stderr)
        if last_good: return last_good, "last good"
    with open(os.path.join(ROOT, "saved-days.json")) as f:
        return {"days": json.load(f), "weather": CALM, "haze": None}, "saved"


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        data, origin = inputs()
        svg = scene(data["days"], datetime.now(timezone.utc), readings(data["weather"], data["haze"]))[0].encode()
        self.send_response(200)
        self.send_header("Content-Type", "image/svg+xml; charset=utf-8")
        # visitors and GitHub's image proxy must always ask again; Vercel may reuse a drawing for 10 seconds
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate, max-age=0")
        self.send_header("Vercel-CDN-Cache-Control", "max-age=10" if origin == "live" else "no-store")
        self.send_header("X-Skyline-Data", origin)
        self.send_header("Content-Length", str(len(svg)))
        self.end_headers()
        self.wfile.write(svg)
