#!/usr/bin/env python3
import http.server
import urllib.parse

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == '/health':
            self.send_response(200)
            self.send_header('Content-Type', 'text/plain')
            self.end_headers()
            self.wfile.write(b'ok')
        elif parsed.path == '/add':
            query = urllib.parse.parse_qs(parsed.query)
            a = int(query.get('a', [0])[0])
            b = int(query.get('b', [0])[0])
            self.send_response(200)
            self.send_header('Content-Type', 'text/plain')
            self.end_headers()
            self.wfile.write(str(a + b).encode())
        else:
            self.send_response(404)
            self.send_header('Content-Type', 'text/plain')
            self.end_headers()
            self.wfile.write(b'Not Found')

if __name__ == '__main__':
    server = http.server.HTTPServer(('0.0.0.0', 8000), Handler)
    server.serve_forever()