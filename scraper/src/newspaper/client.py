"""HTTP client for O Heraldo ePaper (epaper.heraldgoa.in) with retry and backoff."""

from __future__ import annotations

import logging
import re
import time
from datetime import date, datetime
from pathlib import Path
from typing import List, Optional, Tuple
from urllib.parse import urljoin, urlparse, parse_qs

import requests
from bs4 import BeautifulSoup

from config import PipelineConfig
from models import EditionInfo, PageInfo

logger = logging.getLogger(__name__)

# Matches /epaper/oheraldo/26-12-2026
EDITION_LINK_RE = re.compile(r"/epaper/oheraldo/(\d{2}-\d{2}-\d{4})(?:[/?#\"']|$)")
# Matches /epaper/oheraldo/2026-12-26/page/1 or /epaper/oheraldo/26-12-2026/page/1
PAGE_LINK_RE = re.compile(r"/epaper/oheraldo/(\d{4}-\d{2}-\d{2}|\d{2}-\d{2}-\d{4})/page/(\d+)")
# Matches direct upload image URLs
UPLOAD_IMAGE_RE = re.compile(
    r"https?://epaper\.heraldgoa\.in/uploads/epaper/\d{4}-\d{2}/[a-zA-Z0-9_-]+\.(?:jpg|jpeg|png|webp)",
    re.IGNORECASE,
)


def parse_edition_date(label: str) -> Optional[str]:
    """Convert DD-MM-YYYY or YYYY-MM-DD into canonical YYYY-MM-DD."""
    for fmt in ("%d-%m-%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(label.strip(), fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def format_edition_label(iso_date: str) -> str:
    """Convert YYYY-MM-DD into DD-MM-YYYY."""
    return datetime.strptime(iso_date, "%Y-%m-%d").strftime("%d-%m-%Y")


class HeraldEpaperClient:
    """Fetches edition availability, page lists, and page images from O Heraldo ePaper."""

    def __init__(self, config: Optional[PipelineConfig] = None, session: Optional[requests.Session] = None) -> None:
        self.config = config or PipelineConfig()
        self.session = session or requests.Session()
        self.session.headers.update({"User-Agent": self.config.user_agent})

    def _get(self, url: str) -> requests.Response:
        last_exc: Optional[Exception] = None
        for attempt in range(1, self.config.max_retries + 1):
            try:
                resp = self.session.get(url, timeout=self.config.request_timeout)
                if resp.status_code == 200:
                    return resp
                if 500 <= resp.status_code < 600:
                    raise requests.HTTPError(f"Server error {resp.status_code} for {url}")
                resp.raise_for_status()
            except (requests.RequestException, OSError) as exc:
                last_exc = exc
                if attempt < self.config.max_retries:
                    delay = self.config.retry_backoff * (2 ** (attempt - 1))
                    logger.warning("Request failed (%s), retrying in %.1fs (%d/%d): %s",
                                   url, delay, attempt, self.config.max_retries, exc)
                    time.sleep(delay)
        raise RuntimeError(f"Failed to fetch {url} after {self.config.max_retries} attempts: {last_exc}")

    def discover_latest_edition(self, detected_at_iso: str) -> Optional[EditionInfo]:
        """Fetch landing page and identify the latest available O Heraldo edition."""
        resp = self._get(self.config.base_url + "/")
        return self.parse_latest_edition_from_html(resp.text, detected_at_iso)

    def parse_latest_edition_from_html(self, html: str, detected_at_iso: str) -> Optional[EditionInfo]:
        """Extract the newest O Heraldo edition date and URL from HTML."""
        soup = BeautifulSoup(html, "lxml")
        candidates: List[Tuple[str, str, str]] = []

        for tag in soup.find_all("a", href=True):
            href = tag["href"]
            match = EDITION_LINK_RE.search(href)
            if match:
                label = match.group(1)
                iso_date = parse_edition_date(label)
                if iso_date:
                    full_url = urljoin(self.config.base_url, f"/epaper/{self.config.edition_slug}/{label}")
                    candidates.append((iso_date, label, full_url))

        if not candidates:
            # Fallback: scan raw HTML for edition links
            for match in EDITION_LINK_RE.finditer(html):
                label = match.group(1)
                iso_date = parse_edition_date(label)
                if iso_date:
                    full_url = urljoin(self.config.base_url, f"/epaper/{self.config.edition_slug}/{label}")
                    candidates.append((iso_date, label, full_url))

        if not candidates:
            return None

        # Pick the most recent publication date
        candidates.sort(key=lambda item: item[0], reverse=True)
        iso_date, label, full_url = candidates[0]
        return EditionInfo(
            publication_date=iso_date,
            edition_label=label,
            edition_url=full_url,
            detected_at=detected_at_iso,
        )

    def fetch_edition_pages(self, edition_url: str) -> List[PageInfo]:
        """Fetch an edition page and return all ordered PageInfo entries."""
        resp = self._get(edition_url)
        return self.parse_edition_pages_from_html(resp.text, edition_url)

    def parse_edition_pages_from_html(self, html: str, edition_url: str) -> List[PageInfo]:
        """Parse page numbers, page URLs, thumbnails, and image URLs from an edition HTML."""
        soup = BeautifulSoup(html, "lxml")
        pages_by_num: dict[int, PageInfo] = {}

        # Extract any imageprocessor?image=... URLs on the page (often page 1)
        direct_images = self._extract_image_urls(html)

        for anchor in soup.find_all("a", href=True):
            href = anchor["href"]
            match = PAGE_LINK_RE.search(href)
            if not match:
                continue
            page_num = int(match.group(2))
            page_url = urljoin(self.config.base_url, href)

            thumb_url = None
            img = anchor.find("img")
            if img and img.get("src"):
                thumb_url = urljoin(self.config.base_url, img["src"])

            if page_num not in pages_by_num:
                pages_by_num[page_num] = PageInfo(
                    page_number=page_num,
                    page_url=page_url,
                    thumbnail_url=thumb_url,
                )
            elif thumb_url and not pages_by_num[page_num].thumbnail_url:
                pages_by_num[page_num].thumbnail_url = thumb_url

        # Derive full-res image URL from thumbnail naming pattern if available:
        # e.g. /uploads/epaper/2026-12/thumbnail-150-6b2ec8aa628f8.jpg -> /uploads/epaper/2026-12/6b2ec8aa628f8.jpg
        for page in pages_by_num.values():
            if page.thumbnail_url and "thumbnail-150-" in page.thumbnail_url:
                page.image_url = page.thumbnail_url.replace("thumbnail-150-", "")

        if 1 in pages_by_num and not pages_by_num[1].image_url and direct_images:
            pages_by_num[1].image_url = direct_images[0]

        return [pages_by_num[k] for k in sorted(pages_by_num.keys())]

    def resolve_page_image_url(self, page: PageInfo) -> Optional[str]:
        """Resolve full-resolution image URL by fetching the individual page HTML if needed."""
        if page.image_url:
            return page.image_url
        resp = self._get(page.page_url)
        urls = self._extract_image_urls(resp.text)
        if urls:
            page.image_url = urls[0]
        return page.image_url

    def download_page_image(self, page: PageInfo, dest_dir: Path) -> Path:
        """Download a page image to dest_dir and return its local path."""
        dest_dir.mkdir(parents=True, exist_ok=True)
        image_url = self.resolve_page_image_url(page)
        if not image_url:
            raise ValueError(f"No image URL found for page {page.page_number} ({page.page_url})")

        ext = Path(urlparse(image_url).path).suffix or ".jpg"
        dest_path = dest_dir / f"page_{page.page_number:03d}{ext}"
        resp = self._get(image_url)
        dest_path.write_bytes(resp.content)
        page.local_image_path = str(dest_path)
        return dest_path

    @staticmethod
    def _extract_image_urls(html: str) -> List[str]:
        urls: List[str] = []
        # Check imageprocessor?image=<encoded_url>
        for match in re.finditer(r"imageprocessor/[^\"'\s]+\?image=([^\"'\s&]+)", html):
            from urllib.parse import unquote
            decoded = unquote(match.group(1))
            if decoded.startswith("http") and decoded not in urls:
                urls.append(decoded)
        # Check direct /uploads/epaper/ URLs (excluding thumbnails)
        for match in UPLOAD_IMAGE_RE.finditer(html):
            url = match.group(0)
            if "thumbnail-" not in url and url not in urls:
                urls.append(url)
        return urls
