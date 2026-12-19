"""
launch_heatmap.py - V2

Starts a local HTTP server for the V2 GPS Coverage Explorer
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

PORT = 8001
HOST = "127.0.0.1"

HEATMAP_FILE = "gps_coverage_heatmap.html"


# ------------------------------------------------------------
# HTTP HANDLER
# ------------------------------------------------------------

class V2Handler(SimpleHTTPRequestHandler):

    def __init__(self, *args, **kwargs):
        super().__init__(
            *args,
            directory=str(OUTPUTS_DIR),
            **kwargs
        )

    def end_headers(self):
        # Prevent browser caching while developing V2.
        self.send_header(
            "Cache-Control",
            "no-store, no-cache, must-revalidate, max-age=0"
        )
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")

        super().end_headers()

    def log_message(self, format, *args):
        # Keep normal request logging.
        try:
            super().log_message(format, *args)
        except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
            pass

    def copyfile(self, source, outputfile):
        """
        Send files to the browser.

        Browsers sometimes cancel an HTTP request while refreshing or
        replacing a page. On Windows this can raise WinError 10053.
        That should not terminate or disturb the local development server.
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
    print("GPS COVERAGE HEATMAP - V2")
    print("=" * 60)
    print()

    # Make sure the generated website exists.
    if not heatmap_path.exists():
        print("ERROR:")
        print()
        print(f"Could not find:")
        print(f"  {heatmap_path}")
        print()
        print("Generate the V2 website first with:")
        print()
        print(r"  python .\website_v2\generate_website_visuals.py")
        print()
        return

    url = f"http://{HOST}:{PORT}/{HEATMAP_FILE}?v=2"

    print("Serving V2 directory:")
    print(f"  {OUTPUTS_DIR}")
    print()

    print("V2 Heatmap:")
    print(f"  {url}")
    print()

    print("V1 remains separate on port 8000.")
    print(f"V2 is running on port {PORT}.")
    print()

    print("Press CTRL+C to stop the V2 server.")
    print()

    try:
        server = ThreadingHTTPServer(
            (HOST, PORT),
            V2Handler
        )

    except OSError as exc:

        print()
        print("Could not start V2 server.")
        print()

        if getattr(exc, "winerror", None) == 10048:
            print(f"Port {PORT} is already being used.")
            print()
            print("Make sure an older V2 server is not still running.")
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
        print("Stopping V2 server...")

    finally:
        server.server_close()

    print("V2 server stopped.")


if __name__ == "__main__":
    main()