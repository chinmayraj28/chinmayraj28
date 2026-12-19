"""The live inputs, shared by every drawing. The CDN keeps them for 10 minutes,
15 at most, so a quiet spell never leaves old weather behind. Only if a source is
down does it serve the last good copy, for up to a day."""
import json, os, sys
from http.server import BaseHTTPRequestHandler

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from live import collect


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            code, body, cache = 200, collect(), "s-maxage=600, stale-while-revalidate=300, stale-if-error=86400"
        except Exception as error:
            print("live data unavailable:", repr(error), file=sys.stderr)
            code, body, cache = 502, {"error": "live data unavailable"}, "no-store"
        body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", cache)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
