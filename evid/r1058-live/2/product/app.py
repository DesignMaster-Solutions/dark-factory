#!/usr/bin/env python3
import http.server
import socketserver
from urllib.parse import urlparse, parse_qs

PORT = 8000

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)
        
        if path == '/health':
            self.send_response(200)
            self.send_header('Content-type', 'text/plain')
            self.end_headers()
            self.wfile.write(b'ok')
        elif path == '/add':
            a = int(query.get('a', [0])[0])
            b = int(query.get('b', [0])[0])
            result = a + b
            self.send_response(200)
            self.send_header('Content-type', 'text/plain')
            self.end_headers()
            self.wfile.write(str(result).encode())
        else:
            self.send_response(404)
            self.send_header('Content-type', 'text/plain')
            self.end_headers()
            self.wfile.write(b'Not Found')
    
    def log_message(self, format, *args):
        pass

with socketserver.TCPServer(('', PORT), Handler) as httpd:
    httpd.serve_forever()