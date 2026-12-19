"""
launch_heatmap.py - V3

Starts a local HTTP server for the V3 GPS Coverage Explorer
and automatically opens the heatmap in the default browser.
"""

from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import threading
import webbrowser
import time


# ------------------------------------------------------------
# PATHS
# ------------------------------------------------------------

HERE = Path(__file__).resolve().parent
OUTPUTS_DIR = HERE / "outputs"

# V1 = 8000
# V2 = 8001
# V3 = 8002
PORT = 8002
HOST = "127.0.0.1"

HEATMAP_FILE = "gps_coverage_heatmap.html"


# ------------------------------------------------------------
# HTTP HANDLER
# ------------------------------------------------------------

class V3Handler(SimpleHTTPRequestHandler):

    def __init__(self, *args, **kwargs):
        super().__init__(
            *args,
            directory=str(OUTPUTS_DIR),
            **kwargs
        )

    def end_headers(self):
        # Prevent browser caching while developing V3.
        self.send_header(
            "Cache-Control",
            "no-store, no-cache, must-revalidate, max-age=0"
        )
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")

        super().end_headers()

    def log_message(self, format, *args):
        try:
            super().log_message(format, *args)
        except (
            ConnectionAbortedError,
            ConnectionResetError,
            BrokenPipeError
        ):
            pass

    def copyfile(self, source, outputfile):
        """
        Send files to the browser.

        Browsers sometimes cancel an HTTP request while refreshing or
        replacing a page. On Windows this can raise WinError 10053.
        That should not terminate the local development server.
        """
        try:
            super().copyfile(source, outputfile)

        except (
            ConnectionAbortedError,
            ConnectionResetError,
            BrokenPipeError
        ):
            pass


# ------------------------------------------------------------
# OPEN BROWSER
# ------------------------------------------------------------

def open_browser(url):
    """
    Give the server a moment to start before opening the page.
    """
    time.sleep(0.8)

    try:
        webbrowser.open_new_tab(url)
    except Exception:
        pass


# ------------------------------------------------------------
# MAIN
# ------------------------------------------------------------

def main():

    heatmap_path = OUTPUTS_DIR / HEATMAP_FILE

    print()
    print("=" * 60)
    print("GPS COVERAGE HEATMAP - V3")
    print("=" * 60)
    print()

    # Make sure the generated V3 website exists.
    if not heatmap_path.exists():
        print("ERROR:")
        print()
        print("Could not find:")
        print(f"  {heatmap_path}")
        print()
        print("Generate the V3 website first with:")
        print()
        print(r"  python .\website_v3\generate_website_visuals.py")
        print()
        return

    url = f"http://{HOST}:{PORT}/{HEATMAP_FILE}?v=3"

    print("Serving V3 directory:")
    print(f"  {OUTPUTS_DIR}")
    print()

    print("V3 Heatmap:")
    print(f"  {url}")
    print()

    print("V1 remains separate on port 8000.")
    print("V2 remains separate on port 8001.")
    print(f"V3 is running on port {PORT}.")
    print()

    print("Press CTRL+C to stop the V3 server.")
    print()

    try:
        server = ThreadingHTTPServer(
            (HOST, PORT),
            V3Handler
        )

    except OSError as exc:

        print()
        print("Could not start V3 server.")
        print()

        if getattr(exc, "winerror", None) == 10048:
            print(f"Port {PORT} is already being used.")
            print()
            print("Make sure an older V3 server is not still running.")
        else:
            print(exc)

        return

    # Open browser only after the server has been created.
    browser_thread = threading.Thread(
        target=open_browser,
        args=(url,),
        daemon=True
    )

    browser_thread.start()

    try:
        server.serve_forever()

    except KeyboardInterrupt:
        print()
        print()
        print("Stopping V3 server...")

    finally:
        server.server_close()

    print("V3 server stopped.")


if __name__ == "__main__":
    main()