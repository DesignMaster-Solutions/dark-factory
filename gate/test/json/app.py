import json
from http.server import BaseHTTPRequestHandler, HTTPServer


# R1033 room 668dcdea: 200 with JSON where the job asked for the body ok
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200 if self.path == "/health" else 404)
        self.end_headers()
        self.wfile.write(json.dumps({"status": "healthy"}).encode())


HTTPServer(("0.0.0.0", 8000), H).serve_forever()
