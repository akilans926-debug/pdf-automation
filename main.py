"""
main.py
-------
Master runner. Runs all scrapers daily, detects changes,
downloads new/updated PDFs, saves to GitHub, generates Excel report.

Run locally:
    python main.py

GitHub Actions runs this automatically every day at 6:30 AM IST.
"""

# ── Windows encoding fix ──────────────────────────────────────────────────────
import sys, io
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

# ── Auto-install dependencies ─────────────────────────────────────────────────
import subprocess

def _ensure(*packages):
    for pkg in packages:
        mod = pkg.replace("-", "_").split("[")[0]
        try:
            __import__(mod)
        except ImportError:
            print(f"[*] Installing {pkg} ...")
            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", pkg, "-q"],
                stdout=subprocess.DEVNULL,
            )

_ensure("requests", "beautifulsoup4", "lxml", "openpyxl")

# ── Imports ───────────────────────────────────────────────────────────────────
import os
from datetime import datetime

from db.tracker import init_db, get_connection, fetch_all
from scrapers.all_scrapers import ALL_SCRAPERS
from reports.excel_report import generate

# ── Ensure folders exist ──────────────────────────────────────────────────────
os.makedirs("downloads", exist_ok=True)
os.makedirs("reports",   exist_ok=True)
os.makedirs("db",        exist_ok=True)

# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    start = datetime.now()

    print("=" * 60)
    print("  PDF Automation System")
    print(f"  Started: {start.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  Sites  : {len(ALL_SCRAPERS)}")
    print("=" * 60)

    # Init DB
    init_db()
    con = get_connection()

    total_success = 0
    total_fail    = 0
    total_skip    = 0

    # Run each scraper
    for ScraperClass in ALL_SCRAPERS:
        scraper = ScraperClass()
        results = scraper.run(con)

        for r in results:
            s = r.get("status", "").lower()
            if "downloaded" in s or "updated" in s:
                total_success += 1
            elif "skip" in s or "no_change" in s:
                total_skip += 1
            else:
                total_fail += 1

    # Generate Excel report
    all_rows   = fetch_all(con)
    con.close()

    report_path = generate(all_rows)

    end      = datetime.now()
    duration = (end - start).seconds // 60

    print("\n" + "=" * 60)
    print("  Run Complete!")
    print(f"  Duration   : {duration} min")
    print(f"  Downloaded : {total_success}")
    print(f"  Skipped    : {total_skip}  (no change)")
    print(f"  Failed     : {total_fail}")
    print(f"  Report     : {os.path.abspath(report_path)}")
    print("=" * 60)

    # Exit with error code if too many failures (GitHub Actions alert)
    if total_fail > 50:
        print(f"\n[WARN] {total_fail} failures -- check the Excel report.")
        sys.exit(1)


if __name__ == "__main__":
    main()