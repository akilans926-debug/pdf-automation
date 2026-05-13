
import os, re, urllib.parse
import requests
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
from bs4 import BeautifulSoup
import openpyxl

from base import BaseScraper, sanitize

LINKS_FILE = "links.xlsx"   # in repo root


# ── Read Excel ────────────────────────────────────────────────────────────────
def load_links(filepath: str = LINKS_FILE) -> list[dict]:
    """
    Read links.xlsx and return list of active rows as dicts.
    Skips header (row1), notes (row2), and rows where Active != YES.
    """
    if not os.path.exists(filepath):
        print(f"[WARN] {filepath} not found -- no Excel links loaded.")
        return []

    wb   = openpyxl.load_workbook(filepath, read_only=True, data_only=True)
    ws   = wb["Links"]
    rows = []

    for i, row in enumerate(ws.iter_rows(min_row=3, values_only=True)):
        site_name  = str(row[0] or "").strip()
        page_url   = str(row[1] or "").strip()
        direct_url = str(row[2] or "").strip()
        category   = str(row[3] or "").strip()
        active     = str(row[4] or "").strip().upper()

        # Skip empty or inactive rows
        if not site_name or active != "YES":
            continue
        if not page_url and not direct_url:
            continue

        # Sanitize category folder name
        category = re.sub(r"[^\w]", "_", category).strip("_") or "misc"

        rows.append({
            "site_name":  site_name,
            "page_url":   page_url,
            "direct_url": direct_url,
            "category":   category,
        })

    wb.close()
    print(f"[*] Loaded {len(rows)} active links from {filepath}")
    return rows


# ── Dynamic Scraper ───────────────────────────────────────────────────────────
class ExcelDrivenScraper(BaseScraper):
    """
    One instance per row in links.xlsx.
    Handles both Page URL (auto-find all PDFs) and Direct PDF URL.
    """

    def __init__(self, row: dict):
        self.SITE_NAME  = row["site_name"]
        self.OUTPUT_DIR = row["category"]
        self._page_url  = row["page_url"]
        self._direct_url = row["direct_url"]
        super().__init__()

    def get_base_url(self):
        url = self._page_url or self._direct_url
        parts = urllib.parse.urlparse(url)
        return f"{parts.scheme}://{parts.netloc}"

    def get_documents(self) -> list[dict]:
        # Case 1: Direct PDF URL (fixed link like GST Tribunal Rules)
        if self._direct_url and not self._page_url:
            title = self._guess_title(self._direct_url)
            return [{"title": title, "url": self._direct_url}]

        # Case 2: Page URL -- scrape all PDFs from the page
        if self._page_url:
            docs = self._scrape_page(self._page_url)

            # Also add direct URL if given alongside page URL
            if self._direct_url:
                title = self._guess_title(self._direct_url)
                seen  = {d["url"] for d in docs}
                if self._direct_url not in seen:
                    docs.append({"title": title, "url": self._direct_url})

            return docs

        return []

    def _scrape_page(self, url: str) -> list[dict]:
        """Fetch page and extract all PDF links."""
        try:
            r = self.session.get(url, timeout=30)
            r.raise_for_status()
        except Exception as e:
            print(f"  [ERROR] Could not fetch page: {e}")
            return []

        soup     = BeautifulSoup(r.text, "lxml")
        base_url = self.get_base_url()
        docs     = []
        seen     = set()

        for a in soup.find_all("a", href=True):
            href = a["href"].strip()

            # PDF only
            if not urllib.parse.urlparse(href).path.lower().endswith(".pdf"):
                continue

            full = href if href.startswith("http") else urllib.parse.urljoin(base_url, href)

            if full in seen:
                continue
            seen.add(full)

            # Get title from link text
            title = re.sub(r"\s+", " ", a.get_text(" ", strip=True)).strip()
            title = re.sub(r"\(\d+[\.\d]*\s*(MB|KB)\)", "", title,
                           flags=re.IGNORECASE).strip()

            # Fallback to parent element text
            if not title or len(title) < 4 or title.lower() in (
                    "download", "pdf", "click here", "here", "view"):
                parent = a.find_parent(["td", "li", "p", "div", "span"])
                if parent:
                    title = re.sub(r"\s+", " ",
                                   parent.get_text(" ", strip=True)).strip()[:150]

            # Final fallback: filename
            if not title or len(title) < 4:
                title = self._guess_title(full)

            docs.append({"title": title, "url": full})

        return docs

    def _guess_title(self, url: str) -> str:
        """Derive a readable title from the PDF filename."""
        fname = urllib.parse.urlparse(url).path.split("/")[-1]
        name  = fname.rsplit(".", 1)[0]
        return re.sub(r"[-_]", " ", name).title() or self.SITE_NAME


# ── Build scraper list from Excel ─────────────────────────────────────────────
def build_excel_scrapers() -> list[ExcelDrivenScraper]:
    """Load links.xlsx and return one scraper per active row."""
    rows = load_links()
    return [ExcelDrivenScraper(row) for row in rows]