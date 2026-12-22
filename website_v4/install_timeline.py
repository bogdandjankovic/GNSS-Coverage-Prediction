"""Enable the optional timeline feature in an existing website_v4 directory."""
from pathlib import Path
import re
import shutil

ROOT = Path(__file__).resolve().parent
SERVER = ROOT / "v4_server.py"
INDEX = ROOT / "index_v4.html"
SERVER_ADD = "\n\n# GPS minute-by-minute timeline\nfrom pnw_timeline import router as timeline_router\napp.include_router(timeline_router)\n"
SCRIPT_ADD = '<script src="/timeline-tools.js"></script>'

def main():
    required = [SERVER, INDEX, ROOT / "pnw_heatmap.py",
                ROOT / "pnw_horizon.py", ROOT / "pnw_timeline.py",
                ROOT / "timeline-tools.js"]
    missing = [p.name for p in required if not p.is_file()]
    if missing:
        raise SystemExit("Copy these files into website_v4 first. Missing: " + ", ".join(missing))
    server_text = SERVER.read_text(encoding="utf-8-sig")
    index_text = INDEX.read_text(encoding="utf-8-sig")
    changes = []
    if "app.include_router(timeline_router)" not in server_text:
        updated = server_text.rstrip() + SERVER_ADD
        compile(updated, str(SERVER), "exec")
        changes.append((SERVER, updated))
    if SCRIPT_ADD not in index_text:
        updated, n = re.subn(r"</body\s*>", SCRIPT_ADD + "\n</body>", index_text, count=1, flags=re.I)
        if n != 1:
            raise SystemExit("No closing body tag in index_v4.html; no files changed.")
        changes.append((INDEX, updated))
    for path, _ in changes:
        backup = path.with_name(path.name + ".before_timeline.bak")
        if backup.exists():
            raise SystemExit(f"Backup already exists: {backup.name}. Restore or rename it before retrying.")
    for path, _ in changes:
        shutil.copy2(path, path.with_name(path.name + ".before_timeline.bak"))
    for path, updated in changes:
        path.write_text(updated, encoding="utf-8")
        print(f"Updated {path.name}; original backed up.")
    print("Timeline Export is enabled. Restart V4 and reload the browser.")

if __name__ == "__main__":
    main()
