"""Local website for the IPO GMP table. Run start.cmd, or: python server.py --open"""
import json
import sys
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import requests

import investorgain_gmp as gmp

PORT = 8765
URL = f"http://localhost:{PORT}"
PAGE = Path(__file__).with_name("index.html")


def fetch():
    resp = requests.get(gmp.build_url(), headers=gmp.HEADERS, timeout=20)
    resp.raise_for_status()
    rows = [gmp.parse(r) for r in gmp.find_rows(resp.json())]
    if not rows:
        raise ValueError("No rows found. InvestorGain may have changed its API.")
    return {"fetched": datetime.now().strftime("%d %b %Y, %H:%M:%S"), "rows": rows}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/":
            self.reply(200, "text/html", PAGE.read_bytes())
        elif path == "/api/gmp":
            try:
                status, data = 200, fetch()
            except (requests.RequestException, ValueError) as e:
                status, data = 502, {"error": f"Could not fetch data: {e}"}
            self.reply(status, "application/json", json.dumps(data).encode())
        else:
            self.reply(404, "text/plain", b"Not found")

    def reply(self, status, kind, body):
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


class Server(ThreadingHTTPServer):
    # On Windows, address reuse would let two copies share the port.
    allow_reuse_address = False
    daemon_threads = True


def main():
    open_browser = "--open" in sys.argv
    try:
        server = Server(("127.0.0.1", PORT), Handler)  # this PC only
    except OSError as e:
        if open_browser:
            webbrowser.open(URL)
        sys.exit(f"Could not start on port {PORT}. It may already be running: {URL}\n{e}")
    print(f"IPO GMP website: {URL}\nPress Ctrl+C to stop.", flush=True)
    if open_browser:
        webbrowser.open(URL)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
