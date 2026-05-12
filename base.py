"""
scrapers/base_scraper.py
------------------------
Base class for all scrapers.
Handles: session setup, download, hash check, DB write.
Each child scraper only needs to implement get_documents().
"""

import os, re, time
import requests
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from db.tracker import compute_hash, has_changed, upsert

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

MAX_RETRY = 3
DELAY     = 1.5


def sanitize(name: str) -> str:
    name = re.sub(r'[\\/:*?"<>|]', "-", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name[:180] or "untitled"


class BaseScraper:
    """
    Subclass this and implement:
        SITE_NAME  -- short name e.g. "NABL"
        OUTPUT_DIR -- folder inside downloads/
        get_documents() -- returns list of {"title": str, "url": str}
    """

    SITE_NAME  = "unknown"
    OUTPUT_DIR = "unknown"

    def __init__(self):
        self.session = requests.Session()
        self.session.verify = False
        self.session.headers.update(HEADERS)
        self._warmup()

    def _warmup(self):
        try:
            base = "/".join(self.get_base_url().split("/")[:3])
            self.session.get(base + "/", timeout=10)
        except Exception:
            pass

    def get_base_url(self) -> str:
        return "https://example.com"

    def get_documents(self) -> list[dict]:
        """
        Override this in each scraper.
        Return: [{"title": "...", "url": "https://..."}, ...]
        """
        raise NotImplementedError

    def run(self, con) -> list[dict]:
        """
        Main entry: scrape, detect changes, download new/updated PDFs.
        Returns list of result dicts for the Excel report.
        """
        print(f"\n{'='*55}")
        print(f"  {self.SITE_NAME}")
        print(f"{'='*55}")

        try:
            docs = self.get_documents()
        except Exception as e:
            print(f"  [ERROR] get_documents failed: {e}")
            return []

        print(f"  Found {len(docs)} documents")
        results = []

        for i, doc in enumerate(docs, 1):
            title = doc.get("title", "untitled")
            url   = doc.get("url", "")
            if not url:
                continue

            print(f"  [{i:03d}/{len(docs):03d}] {title[:60]}")

            # 1. Compute hash of remote PDF
            new_hash = compute_hash(url, self.session)
            if new_hash is None:
                print(f"           [ERROR] Could not fetch hash")
                upsert(con, self.SITE_NAME, title, url,
                       "", "error", "", "Could not fetch URL")
                results.append(self._result(title, url, "error",
                                            "", "Could not fetch URL"))
                time.sleep(DELAY)
                continue

            # 2. Has it changed?
            changed = has_changed(url, new_hash, con)
            out_dir = os.path.join("downloads", self.OUTPUT_DIR)
            os.makedirs(out_dir, exist_ok=True)
            filepath = os.path.join(out_dir, f"{sanitize(title)}.pdf")

            if not changed and os.path.exists(filepath):
                print(f"           [SKIP] No change")
                upsert(con, self.SITE_NAME, title, url,
                       new_hash, "skipped", filepath, "")
                results.append(self._result(title, url, "skipped", filepath))
                time.sleep(0.3)
                continue

            # 3. Download
            ok, err = self._download(url, filepath)
            if ok:
                status = "downloaded" if not has_changed(url, new_hash, con) is False else "updated"
                kb = os.path.getsize(filepath) / 1024
                print(f"           [OK] Saved ({kb:.1f} KB)")
                upsert(con, self.SITE_NAME, title, url,
                       new_hash, "downloaded", filepath, "")
                results.append(self._result(title, url, "downloaded", filepath))
            else:
                print(f"           [FAIL] {err}")
                upsert(con, self.SITE_NAME, title, url,
                       new_hash, "failed", "", err)
                results.append(self._result(title, url, "failed", "", err))

            time.sleep(DELAY)

        return results

    def _download(self, url: str, filepath: str):
        for attempt in range(1, MAX_RETRY + 1):
            try:
                r = self.session.get(url, timeout=120, stream=True)
                if r.status_code == 404:
                    return False, "404 Not Found"
                r.raise_for_status()

                ct = r.headers.get("Content-Type", "").lower()
                if "html" in ct:
                    return False, "Server returned HTML"

                with open(filepath, "wb") as f:
                    for chunk in r.iter_content(16384):
                        if chunk:
                            f.write(chunk)

                if os.path.getsize(filepath) < 100:
                    os.remove(filepath)
                    return False, "File too small"

                with open(filepath, "rb") as f:
                    if f.read(4) != b"%PDF":
                        os.remove(filepath)
                        return False, "Not a valid PDF"

                return True, ""

            except requests.RequestException as e:
                if attempt == MAX_RETRY:
                    return False, str(e)
                time.sleep(3)

        return False, "Max retries exceeded"

    @staticmethod
    def _result(title, url, status, filepath="", remarks=""):
        return {"title": title, "url": url, "status": status,
                "file_path": filepath, "remarks": remarks}