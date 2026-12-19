"""
launch_sat_orbit.py

Launches a visual of Earth displaying GPS and Starlink satellites. Allows user
to choose observer point which filters visible sattelites.

Organization:
    Purdue Northwest

Authors:
    Jesse Dance
    Amadeo Kincaid Rivadeneyra
    Wei Dai

Date:
    2026-08-07
"""

import http.server
import socketserver
import webbrowser
import os
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)

PORT = 8000
DIRECTORY = "."

class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)

def run_server():
    # Change to the directory where the script is located
    script_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(script_dir)
    
    with socketserver.TCPServer(("", PORT), Handler) as httpd:
        print(f"Serving at http://localhost:{PORT}")
        print(f"Open http://localhost:{PORT}/iss_orbit_webgl_final.html to view the visualization")
        
        # specific for this use case
        url = f"http://localhost:{PORT}/outputs/iss_orbit_webgl_final.html"
        print(f"Attempting to open {url} in browser...")
        webbrowser.open(url)
        
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down server.")
            httpd.shutdown()

if __name__ == "__main__":
    run_server()
