#!/usr/bin/env python3
"""
bulk-downloader.py
Download all PDF issues linked from:
https://csmpublishing.org/publications/new-wine-magazine/

Usage examples (Git Bash):
  python bulk-downloader.py
  python bulk-downloader.py --out new_wine_pdfs --sleep 0.5
  python bulk-downloader.py --dry-run
  python bulk-downloader.py --base-url https://csmpublishing.org/publications/new-wine-magazine/
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Optional
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from collections.abc import Sequence

DEFAULT_PAGE_URL = "https://csmpublishing.org/publications/new-wine-magazine/"
DEFAULT_DOWNLOAD_DIR = "new_wine_pdfs"

@dataclass
class DownloadRecord:
    url: str
    out_path: str
    status: str  # downloaded | skipped_exists | failed
    http_status: Optional[int] = None
    bytes: Optional[int] = None
    sha256: Optional[str] = None
    error: Optional[str] = None


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            b = f.read(chunk_size)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def guess_year_from_url(u: str) -> Optional[str]:
    # Typical pattern observed on site:
    # .../wp-content/NewWineArchives/Full_Issues/1986/NewWineMagazine_Issue_11_1986.pdf
    m = re.search(r"/Full_Issues/(\d{4})/", u)
    if m:
        return m.group(1)
    # fallback: year in filename
    m2 = re.search(r"(19\d{2}|20\d{2})", os.path.basename(urlparse(u).path))
    return m2.group(1) if m2 else None


def is_probably_valid_pdf(path: Path, min_size_bytes: int = 1024) -> bool:
    try:
        if not path.exists() or path.stat().st_size < min_size_bytes:
            return False
        with path.open("rb") as f:
            head = f.read(5)
        return head == b"%PDF-"
    except OSError:
        return False


def extract_pdf_links(html: str, base_url: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    links: set[str] = set()

    for a in soup.find_all("a", href=True):
        raw_href = a.get("href")
        if not raw_href:
            continue

        # BeautifulSoup kan ge str eller en lista-lik struktur
        if isinstance(raw_href, str):
            href = raw_href.strip()
        elif isinstance(raw_href, Sequence) and not isinstance(raw_href, (bytes, bytearray)):
            href = " ".join(str(x) for x in raw_href).strip()
        else:
            href = str(raw_href).strip()

        if not href:
            continue

        # Undvik skräplänkar
        if href.startswith(("mailto:", "javascript:")):
            continue
        if href.startswith("#"):
            continue
 
        absolute = urljoin(base_url, href)
        if absolute.lower().endswith(".pdf"):
            links.add(absolute)

    # Extra safety: sometimes PDFs appear in data attributes or weird markup; scan raw HTML too.
    # This finds any http(s) URL ending with .pdf.
    for m in re.findall(r"https?://[^\s\"'>]+\.pdf", html, flags=re.IGNORECASE):
        links.add(m)

    return sorted(links)


def fetch_page(session: requests.Session, url: str, timeout: int) -> str:
    r = session.get(url, timeout=timeout)
    r.raise_for_status()
    return r.text


def download_file(
    session: requests.Session,
    url: str,
    out_path: Path,
    timeout: int,
    retries: int,
    sleep: float,
    verify_pdf_header: bool = True,
) -> DownloadRecord:
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if is_probably_valid_pdf(out_path):
        return DownloadRecord(url=url, out_path=str(out_path), status="skipped_exists")

    last_err: Optional[str] = None
    for attempt in range(1, retries + 1):
        try:
            with session.get(url, stream=True, timeout=timeout) as r:
                http_status = r.status_code
                r.raise_for_status()

                # If server provides content-type, check it (best-effort)
                ctype = (r.headers.get("Content-Type") or "").lower()
                if "pdf" not in ctype and not url.lower().endswith(".pdf"):
                    # Not necessarily fatal; keep going, but flag in case the response is HTML.
                    pass

                tmp_path = out_path.with_suffix(out_path.suffix + ".part")
                bytes_written = 0

                with tmp_path.open("wb") as f:
                    for chunk in r.iter_content(chunk_size=1024 * 256):
                        if chunk:
                            f.write(chunk)
                            bytes_written += len(chunk)

                # Basic validation
                if verify_pdf_header:
                    with tmp_path.open("rb") as f:
                        if f.read(5) != b"%PDF-":
                            raise RuntimeError("Downloaded file does not look like a PDF (missing %PDF- header).")

                tmp_path.replace(out_path)
                digest = sha256_file(out_path)

                if sleep > 0:
                    time.sleep(sleep)

                return DownloadRecord(
                    url=url,
                    out_path=str(out_path),
                    status="downloaded",
                    http_status=http_status,
                    bytes=bytes_written,
                    sha256=digest,
                )
        except Exception as e:
            last_err = f"{type(e).__name__}: {e}"
            # backoff
            time.sleep(min(2.0 * attempt, 8.0))

    return DownloadRecord(url=url, out_path=str(out_path), status="failed", error=last_err)


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Bulk-download New Wine Magazine PDFs.")
    parser.add_argument("--base-url", default=DEFAULT_PAGE_URL, help="Page URL that contains PDF links.")
    parser.add_argument("--out", default="new_wine_pdfs", help="Output directory.")
    parser.add_argument("--timeout", type=int, default=60, help="HTTP timeout seconds.")
    parser.add_argument("--retries", type=int, default=4, help="Retries per file.")
    parser.add_argument("--sleep", type=float, default=0.25, help="Sleep seconds between successful downloads.")
    parser.add_argument("--dry-run", action="store_true", help="Only list what would be downloaded.")
    args = parser.parse_args(argv)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": "bulk-downloader (research; contact: none) python-requests",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }
    )

    print(f"Fetching index page: {args.base_url}")
    html = fetch_page(session, args.base_url, timeout=args.timeout)
    pdf_links = extract_pdf_links(html, base_url=args.base_url)

    print(f"Found {len(pdf_links)} PDF links.")
    if args.dry_run:
        for u in pdf_links:
            print(u)
        return 0

    manifest: list[DownloadRecord] = []

    for i, url in enumerate(pdf_links, start=1):
        fname = os.path.basename(urlparse(url).path)
        year = guess_year_from_url(url) or "unknown_year"
        out_path = out_dir / year / fname

        print(f"[{i}/{len(pdf_links)}] {url} -> {out_path}")
        rec = download_file(
            session=session,
            url=url,
            out_path=out_path,
            timeout=args.timeout,
            retries=args.retries,
            sleep=args.sleep,
        )
        manifest.append(rec)

        if rec.status == "failed":
            print(f"  FAILED: {rec.error}", file=sys.stderr)
        elif rec.status == "skipped_exists":
            print("  SKIPPED (already exists)")

    manifest_path = out_dir / "manifest.json"
    with manifest_path.open("w", encoding="utf-8") as f:
        json.dump([asdict(r) for r in manifest], f, ensure_ascii=False, indent=2)

    # Summary
    downloaded = sum(1 for r in manifest if r.status == "downloaded")
    skipped = sum(1 for r in manifest if r.status == "skipped_exists")
    failed = sum(1 for r in manifest if r.status == "failed")
    print(f"Done. downloaded={downloaded}, skipped={skipped}, failed={failed}")
    print(f"Manifest: {manifest_path}")

    return 0 if failed == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())