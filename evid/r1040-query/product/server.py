#!/usr/bin/env python3
import http.server
import socketserver
from urllib.parse import urlparse, parse_qs

PORT = 8000

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == '/health':
            self.send_response(200)
            self.send_header('Content-type', 'text/plain')
            self.end_headers()
            self.wfile.write(b'ok')
        elif parsed.path == '/add':
            params = parse_qs(parsed.query)
            a = int(params.get('a', [0])[0])
            b = int(params.get('b', [0])[0])
            self.send_response(200)
            self.send_header('Content-type', 'text/plain')
            self.end_headers()
            self.wfile.write(str(a + b).encode())
        else:
            self.send_response(404)
            self.end_headers()

if __name__ == '__main__':
    with socketserver.TCPServer(('', PORT), Handler) as httpd:
        httpd.serve_forever()