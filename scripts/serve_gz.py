#!/usr/bin/env python3
"""Static server that gzips text responses, like GitHub Pages does. Used by perf.sh so Lighthouse measures what a
visitor gets (python -m http.server sends catalog.json as 183 KB; the CDN sends 15 KB).

  python3 scripts/serve_gz.py <dir> <port>
"""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import gzip, os, sys

TEXT = (".html", ".css", ".js", ".json", ".svg", ".txt", ".xml", ".mjs")


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=DIR, **k)

    def log_message(self, *a):
        pass

    def do_GET(self):
        path = self.translate_path(self.path.split("?")[0])
        if os.path.isdir(path):
            path = os.path.join(path, "index.html")
        if os.path.isfile(path) and path.endswith(TEXT) and "gzip" in self.headers.get("Accept-Encoding", ""):
            with open(path, "rb") as f:
                body = gzip.compress(f.read(), 6)
            self.send_response(200)
            self.send_header("Content-Type", self.guess_type(path))
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "max-age=600")
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()


if __name__ == "__main__":
    DIR, port = sys.argv[1], int(sys.argv[2])
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
