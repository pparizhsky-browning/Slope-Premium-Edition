#!/usr/bin/env python3
"""Simple HTTP server for the local WebGL shell.

Run this script from the workspace root. Browsing to http://localhost:8000/ will return
the repo's main index.html shell. Other files are served normally.
"""

import os
import http.server
import socketserver

PORT = int(os.environ.get("PORT", "8000"))


class ReusableTCPServer(socketserver.TCPServer):
    allow_reuse_address = True

class FrontPageHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        # Serve the actual shell entrypoint for local verification.
        if self.path == '/' or self.path == '/index.html':
            self.path = '/index.html'
        return super().do_GET()

if __name__ == '__main__':
    os.chdir(os.path.dirname(__file__))  # serve from script directory
    with ReusableTCPServer(('localhost', PORT), FrontPageHandler) as httpd:
        print(f"Serving on http://localhost:{PORT}/ (front page = index.html)")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down server")
            httpd.server_close()
