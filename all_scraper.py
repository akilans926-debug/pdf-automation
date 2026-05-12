import urllib.parse
import re
from bs4 import BeautifulSoup
from scrapers.base_scraper import BaseScraper

# ── Helper ────────────────────────────────────────────────────────────────────
def clean(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\(\d+[\.\d]*\s*(MB|KB)\)", "", text, flags=re.IGNORECASE)
    return text.strip()


def find_pdf_links(soup, base_url: str) -> list[dict]:
    """Generic: find all <a href='.pdf'> on a page."""
    docs, seen = [], set()
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not urllib.parse.urlparse(href).path.lower().endswith(".pdf"):
            continue
        full = urllib.parse.urljoin(base_url, href)
        if full in seen:
            continue
        seen.add(full)
        title = clean(a.get_text(" ", strip=True))
        if not title or len(title) < 4 or title.lower() in ("download", "pdf", "here"):
            parent = a.find_parent(["td", "li", "p", "div"])
            if parent:
                title = clean(parent.get_text(" ", strip=True))[:150]
        if not title or len(title) < 4:
            fname = urllib.parse.urlparse(full).path.split("/")[-1]
            title = re.sub(r"[-_]", " ", fname.rsplit(".", 1)[0]).title()
        docs.append({"title": title, "url": full})
    return docs


# ── 1. NABL ───────────────────────────────────────────────────────────────────
class NABLScraper(BaseScraper):
    SITE_NAME  = "NABL"
    OUTPUT_DIR = "nabl"
    _DOC_URL   = "https://nabl-india.org/nabl/index.php?c=publicaccredationdoc&m=index&docType=both"

    def get_base_url(self): return "https://nabl-india.org"

    def get_documents(self):
        soup = self._fetch(self._DOC_URL)
        docs, seen = [], set()
        for row in soup.find_all("tr"):
            cells = row.find_all("td")
            if len(cells) < 2:
                continue
            dl = row.find("a", href=lambda h: h and "file_download" in h)
            if not dl:
                continue
            href = dl["href"].strip()
            full = urllib.parse.urljoin("https://nabl-india.org", href)
            # Fix missing /nabl/ in path
            if "nabl-india.org/file_download" in full:
                full = full.replace("nabl-india.org/file_download",
                                    "nabl-india.org/nabl/file_download")
            if full in seen:
                continue
            seen.add(full)
            doc_no  = clean(cells[0].get_text())[:30]
            doc_ttl = clean(cells[1].get_text())
            title   = f"{doc_no} - {doc_ttl}" if doc_no and doc_ttl else doc_ttl or doc_no
            docs.append({"title": title, "url": full})
        return docs

    def _fetch(self, url):
        r = self.session.get(url, timeout=30)
        r.raise_for_status()
        return BeautifulSoup(r.text, "lxml")


# ── 2. NHM ────────────────────────────────────────────────────────────────────
class NHMScraper(BaseScraper):
    SITE_NAME  = "NHM"
    OUTPUT_DIR = "nhm"
    _DOC_URL   = "https://nhm.gov.in/index1.php?lang=1&level=1&sublinkid=197&lid=136"

    def get_base_url(self): return "https://nhm.gov.in"

    def get_documents(self):
        r = self.session.get(self._DOC_URL, timeout=30)
        soup = BeautifulSoup(r.text, "lxml")
        return find_pdf_links(soup, "https://nhm.gov.in")


# ── 3. Ayushman Bharat Haryana ────────────────────────────────────────────────
class AyushmanHaryanaScraper(BaseScraper):
    SITE_NAME  = "Ayushman Bharat Haryana"
    OUTPUT_DIR = "ayushman_haryana"
    _DOC_URL   = "https://ayushmanbharat.haryana.gov.in/policy-guidelines/"

    def get_base_url(self): return "https://ayushmanbharat.haryana.gov.in"

    def get_documents(self):
        r = self.session.get(self._DOC_URL, timeout=30)
        soup = BeautifulSoup(r.text, "lxml")
        docs = []
        seen = set()
        for row in soup.find_all("tr"):
            cells = row.find_all("td")
            if len(cells) < 2:
                continue
            category = clean(cells[1].get_text()) if len(cells) > 1 else ""
            link_cell = cells[2] if len(cells) > 2 else cells[-1]
            for a in link_cell.find_all("a", href=True):
                href = a["href"].strip()
                if not href.lower().endswith(".pdf"):
                    continue
                full = href if href.startswith("http") else urllib.parse.urljoin(self._DOC_URL, href)
                if full in seen:
                    continue
                seen.add(full)
                ltext = clean(a.get_text()).strip()
                ltext = re.sub(r"\(PDF.*?\)", "", ltext, flags=re.IGNORECASE).strip()
                title = f"{category} - {ltext}" if ltext else category
                docs.append({"title": title, "url": full})
        return docs


# ── 4. FSSAI Regulations ──────────────────────────────────────────────────────
class FSSAIRegulationsScraper(BaseScraper):
    SITE_NAME  = "FSSAI Regulations"
    OUTPUT_DIR = "fssai_regulations"
    _DOC_URL   = "https://www.fssai.gov.in/cms/food-safety-and-standards-regulations.php"

    def get_base_url(self): return "https://www.fssai.gov.in"

    def get_documents(self):
        r = self.session.get(self._DOC_URL, timeout=30)
        soup = BeautifulSoup(r.text, "lxml")
        return find_pdf_links(soup, "https://www.fssai.gov.in")


# ── 5. FSSAI Amendments ───────────────────────────────────────────────────────
class FSSAIAmendmentsScraper(BaseScraper):
    SITE_NAME  = "FSSAI Amendments"
    OUTPUT_DIR = "fssai_amendments"
    _DOC_URL   = "https://www.fssai.gov.in/cms/amendment-fss-fps-fa.php"

    def get_base_url(self): return "https://www.fssai.gov.in"

    def get_documents(self):
        r = self.session.get(self._DOC_URL, timeout=30)
        soup = BeautifulSoup(r.text, "lxml")
        return find_pdf_links(soup, "https://www.fssai.gov.in")


# ── 6. Sarkaria Commission ────────────────────────────────────────────────────
class SarkariaScraper(BaseScraper):
    SITE_NAME  = "Interstate Council - Sarkaria Commission"
    OUTPUT_DIR = "sarkaria_commission"
    _DOC_URL   = "https://interstatecouncil.gov.in/report-of-the-sarkaria-commission/"

    def get_base_url(self): return "https://interstatecouncil.gov.in"

    def get_documents(self):
        r = self.session.get(self._DOC_URL, timeout=30)
        soup = BeautifulSoup(r.text, "lxml")
        return find_pdf_links(soup, "https://interstatecouncil.gov.in")


# ── 7. Pharma Department Acts ─────────────────────────────────────────────────
class PharmaScraper(BaseScraper):
    SITE_NAME  = "Pharma Department Acts"
    OUTPUT_DIR = "pharma_acts"
    _DOC_URL   = "https://pharma-dept.gov.in/act"

    def get_base_url(self): return "https://pharma-dept.gov.in"

    def get_documents(self):
        r = self.session.get(self._DOC_URL, timeout=30)
        soup = BeautifulSoup(r.text, "lxml")
        docs, seen = [], set()
        for row in soup.find_all("tr"):
            cells = row.find_all("td")
            if len(cells) < 2:
                continue
            title = clean(cells[1].get_text()) if len(cells) > 1 else ""
            link  = row.find("a", href=lambda h: h and h.lower().endswith(".pdf"))
            if not link or not title:
                continue
            full = urllib.parse.urljoin("https://pharma-dept.gov.in", link["href"])
            if full not in seen:
                seen.add(full)
                docs.append({"title": title, "url": full})
        return docs


# ── 8. UIDAI Regulations ──────────────────────────────────────────────────────
class UIDAIScraper(BaseScraper):
    SITE_NAME  = "UIDAI Regulations"
    OUTPUT_DIR = "uidai_regulations"
    _DOC_URL   = "https://uidai.gov.in/en/about-uidai/legal-framework/regulations.html"

    def get_base_url(self): return "https://uidai.gov.in"

    def get_documents(self):
        r = self.session.get(self._DOC_URL, timeout=30)
        soup = BeautifulSoup(r.text, "lxml")
        return find_pdf_links(soup, "https://uidai.gov.in")


# ── 9. ICAI Ind AS 2025-26 Vol I ──────────────────────────────────────────────
class ICAIIndASScraper(BaseScraper):
    SITE_NAME  = "ICAI Ind AS 2025-26 Vol I"
    OUTPUT_DIR = "icai_ind_as"

    def get_base_url(self): return "https://www.icai.org"

    def get_documents(self):
        return [
            {"title": "Ind AS 101 - First-time Adoption of Indian Accounting Standards",
             "url": "https://indasaccess.icai.org/download/2026/asb2026/1079/1079indas2025-26-101.pdf"},
            {"title": "Ind AS 102 - Share-based Payment",
             "url": "https://indasaccess.icai.org/download/2026/asb2026/1080/1080indas2025-26-102.pdf"},
            {"title": "Ind AS 103 - Business Combinations",
             "url": "https://indasaccess.icai.org/download/2026/asb2026/1081/1081indas2025-26-103.pdf"},
            {"title": "Ind AS 104 - Insurance Contracts",
             "url": "https://indasaccess.icai.org/download/2026/asb2026/1082/1082indas2025-26-104.pdf"},
            {"title": "Ind AS 105 - Non-current Assets Held for Sale and Discontinued Operations",
             "url": "https://indasaccess.icai.org/download/2026/asb2026/1083/1083indas2025-26-105.pdf"},
            {"title": "Ind AS 106 - Exploration for and Evaluation of Mineral Resources",
             "url": "https://indasaccess.icai.org/download/2026/asb2026/1084/1084indas2025-26-106.pdf"},
            {"title": "Ind AS 107 - Financial Instruments Disclosures",
             "url": "https://indasaccess.icai.org/download/2026/asb2026/1085/1085indas2025-26-107.pdf"},
            {"title": "Ind AS 108 - Operating Segments",
             "url": "https://indasaccess.icai.org/download/2026/asb2026/1086/1086indas2025-26-108.pdf"},
            {"title": "Ind AS 109 - Financial Instruments",
             "url": "https://indasaccess.icai.org/download/2026/asb2026/1087/1087indas2025-26-109.pdf"},
            {"title": "Ind AS 110 - Consolidated Financial Statements",
             "url": "https://indasaccess.icai.org/download/2026/asb2026/1088/1088indas2025-26-110.pdf"},
            {"title": "Ind AS 111 - Joint Arrangements",
             "url": "https://indasaccess.icai.org/download/2026/asb2026/1089/1089indas2025-26-111.pdf"},
            {"title": "Ind AS 112 - Disclosure of Interests in Other Entities",
             "url": "https://indasaccess.icai.org/download/2026/asb2026/1090/1090indas2025-26-112.pdf"},
            {"title": "Ind AS 113 - Fair Value Measurement",
             "url": "https://indasaccess.icai.org/download/2026/asb2026/1091/1091indas2025-26-113.pdf"},
            {"title": "Ind AS 114 - Regulatory Deferral Accounts",
             "url": "https://indasaccess.icai.org/download/2026/asb2026/1092/1092indas2025-26-114.pdf"},
            {"title": "Ind AS 115 - Revenue from Contracts with Customers",
             "url": "https://indasaccess.icai.org/download/2026/asb2026/1093/1093indas2025-26-115.pdf"},
            {"title": "Ind AS 116 - Leases",
             "url": "https://indasaccess.icai.org/download/2026/asb2026/1094/1094indas2025-26-116.pdf"},
            {"title": "Ind AS 117 - Insurance Contracts",
             "url": "https://indasaccess.icai.org/download/2026/asb2026/1095/1095indas2025-26-117.pdf"},
        ]


# ── 10. ICAI Auditing Standards ───────────────────────────────────────────────
class ICAIAuditingScraper(BaseScraper):
    SITE_NAME  = "ICAI Auditing Standards"
    OUTPUT_DIR = "icai_auditing"
    _DOC_URL   = "https://www.icai.org/post/auditing-review-and-other-standards-formerly-known-as-aas-complete-text"

    def get_base_url(self): return "https://www.icai.org"

    def get_documents(self):
        r = self.session.get(self._DOC_URL, timeout=30)
        soup = BeautifulSoup(r.text, "lxml")
        return find_pdf_links(soup, "https://resource.cdn.icai.org")


# ── 11. NCBC OBC Lists ────────────────────────────────────────────────────────
class NCBCScraper(BaseScraper):
    SITE_NAME  = "NCBC OBC Lists"
    OUTPUT_DIR = "ncbc_obc"

    STATES = [
        ("Andaman and Nicobar Islands", "andaman"),
        ("Andhra Pradesh",              "ap"),
        ("Arunachal Pradesh",           "arunachal"),
        ("Assam",                       "assam"),
        ("Bihar",                       "bihar"),
        ("Chandigarh",                  "chandigarh"),
        ("Chhattisgarh",                "chhattisgarh"),
        ("Dadra and Nagar Haveli",      "dadra"),
        ("Daman and Diu",               "daman"),
        ("Delhi",                       "delhi"),
        ("Goa",                         "goa"),
        ("Gujarat",                     "gujarat"),
        ("Haryana",                     "haryana"),
        ("Himachal Pradesh",            "hp"),
        ("Jammu and Kashmir",           "jk"),
        ("Jharkhand",                   "jharkhand"),
        ("Karnataka",                   "karnataka"),
        ("Kerala",                      "kerala"),
        ("Lakshadweep",                 "lakshadweep"),
        ("Madhya Pradesh",              "mp"),
        ("Maharashtra",                 "maharashtra"),
        ("Manipur",                     "manipur"),
        ("Meghalaya",                   "meghalaya"),
        ("Mizoram",                     "mizoram"),
        ("Nagaland",                    "nagaland"),
        ("Odisha",                      "odisha"),
        ("Puducherry",                  "puducherry"),
        ("Punjab",                      "punjab"),
        ("Rajasthan",                   "rajasthan"),
        ("Sikkim",                      "sikkim"),
        ("Tamil Nadu",                  "tn"),
        ("Telangana",                   "telangana"),
        ("Tripura",                     "tripura"),
        ("Uttar Pradesh",               "up"),
        ("Uttarakhand",                 "uttarakhand"),
        ("West Bengal",                 "wb"),
    ]

    def get_base_url(self): return "https://ncbc.nic.in"

    def get_documents(self):
        return [
            {"title": f"OBC List - {name}",
             "url": f"https://ncbc.nic.in/writereaddata/cl/{fname}.pdf"}
            for name, fname in self.STATES
        ]


# ── ALL SCRAPERS LIST ─────────────────────────────────────────────────────────
# Add / remove scrapers here to control what runs daily
ALL_SCRAPERS = [
    NABLScraper,
    NHMScraper,
    AyushmanHaryanaScraper,
    FSSAIRegulationsScraper,
    FSSAIAmendmentsScraper,
    SarkariaScraper,
    PharmaScraper,
    UIDAIScraper,
    ICAIIndASScraper,
    ICAIAuditingScraper,
    NCBCScraper,
]