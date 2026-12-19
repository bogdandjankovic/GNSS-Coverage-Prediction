"""
launch_heatmap.py

Launches a global satellite reception-based heatmap of Earth, including GPS and
Starlink satellites.

Organization:
    Purdue Northwest

Authors:
    Jesse Dance
    Wei Dai

Date:
    2026-05-01
"""

import http.server
import socketserver
import webbrowser
import os
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)

PORT = 8000
DIRECTORY = str(Path(__file__).parent / "outputs")

class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)

def run_server():
    required_file = Path(DIRECTORY) / "constellations.json"
    if not required_file.exists():
        raise FileNotFoundError(
            f"Required file not found: {required_file}\n"
            "Make sure to generate the satellite constellation data using generate_webgl_data.py"
        )
    with socketserver.TCPServer(("", PORT), Handler) as httpd:
        print(f"Serving at http://localhost:{PORT}")
        print(f"Open http://localhost:{PORT}/iss_orbit_webgl_final.html to view the visualization")
        
        # specific for this use case
        url = f"http://localhost:{PORT}/gps_coverage_heatmap.html"
        print(f"Attempting to open {url} in browser...")
               try:
            chrome_paths = [
                "C:/Program Files/Google/Chrome/Application/chrome.exe %s",
                "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe %s",
            ]
            opened = False
            for path in chrome_paths:
                try:
                    webbrowser.get(path).open(url)
                    opened = True
                    break
                except webbrowser.Error:
                    continue
            if not opened:
                webbrowser.open(url)
        except Exception:
            webbrowser.open(url)
        
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down server.")
            httpd.shutdown()

if __name__ == "__main__":
    run_server()
