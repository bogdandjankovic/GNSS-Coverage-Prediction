"""
launch_heatmap.py

Launches the GPS coverage heatmap visualization.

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


# ------------------------------------------------------------
# Paths
# ------------------------------------------------------------

HERE = Path(__file__).resolve().parent
OUTPUTS_DIR = HERE / "outputs"

os.chdir(HERE)

PORT = 8000


# ------------------------------------------------------------
# HTTP handler
# ------------------------------------------------------------

class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(
            *args,
            directory=str(OUTPUTS_DIR),
            **kwargs
        )


# ------------------------------------------------------------
# Server
# ------------------------------------------------------------

def run_server():

    # Make sure required files exist
    constellations_file = OUTPUTS_DIR / "constellations.json"
    heatmap_file = OUTPUTS_DIR / "gps_coverage_heatmap.html"

    if not constellations_file.exists():
        raise FileNotFoundError(
            f"\nRequired file not found:\n"
            f"{constellations_file}\n\n"
            "Run:\n"
            "python .\\website\\generate_webgl_data.py\n"
        )

    if not heatmap_file.exists():
        raise FileNotFoundError(
            f"\nHeatmap HTML not found:\n"
            f"{heatmap_file}\n\n"
            "Run:\n"
            "python .\\website\\generate_website_visuals.py\n"
        )

    url = f"http://localhost:{PORT}/gps_coverage_heatmap.html"

    # Allow quick restart of server
    socketserver.TCPServer.allow_reuse_address = True

    with socketserver.TCPServer(("", PORT), Handler) as httpd:

        print()
        print("=" * 60)
        print("GPS COVERAGE HEATMAP")
        print("=" * 60)
        print()
        print(f"Serving directory:")
        print(f"  {OUTPUTS_DIR}")
        print()
        print(f"Heatmap:")
        print(f"  {url}")
        print()
        print("Press CTRL+C to stop the server.")
        print()

        # ----------------------------------------------------
        # Open browser
        # ----------------------------------------------------

        try:

            chrome_paths = [
                "C:/Program Files/Google/Chrome/Application/chrome.exe %s",
                "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe %s",
            ]

            opened = False

            for chrome_path in chrome_paths:
                try:
                    webbrowser.get(chrome_path).open(url)
                    opened = True
                    break
                except webbrowser.Error:
                    continue

            if not opened:
                webbrowser.open(url)

        except Exception as error:
            print(f"Could not automatically open browser: {error}")
            print(f"Open manually: {url}")

        # ----------------------------------------------------
        # Run server
        # ----------------------------------------------------

        try:
            httpd.serve_forever()

        except KeyboardInterrupt:
            print()
            print("Stopping GPS heatmap server...")

        finally:
            httpd.server_close()


# ------------------------------------------------------------
# Main
# ------------------------------------------------------------

if __name__ == "__main__":
    run_server()