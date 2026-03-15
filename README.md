# Bulk Downloader

UPDATE: This project is now closed. It has done its job!

## Purpose

Bulk download PDFs from an archive index page, organizing files by year and generating a manifest with checksums. Designed for offline preservation and research workflows.

---

## Description

A Python script (`bulk-downloader.py`) for bulk downloading PDF issues from an index page (default: *New Wine Magazine* archive).

The script:

* Fetches an index page
* Extracts all unique `.pdf` links
* Downloads files with retry support
* Skips already downloaded valid PDFs
* Organizes files by year (when detectable from URL)
* Generates a `manifest.json` with metadata (status, size, SHA256, etc.)

---

## Requirements

* Python 3.9+
* Windows (tested via Git Bash) or macOS/Linux

Install dependencies:

```sh
python -m pip install --upgrade pip
python -m pip install requests beautifulsoup4
```

---

## Usage

Basic:

```sh
python bulk-downloader.py
```

With options:

```sh
python bulk-downloader.py --out new_wine_pdfs --sleep 0.5
python bulk-downloader.py --dry-run
python bulk-downloader.py --base-url https://csmpublishing.org/publications/new-wine-magazine/
```

### Optional arguments

| Argument     | Description                                 |
| ------------ | ------------------------------------------- |
| `--base-url` | Page containing PDF links                   |
| `--out`      | Output directory (default: `new_wine_pdfs`) |
| `--sleep`    | Delay between downloads (seconds)           |
| `--timeout`  | HTTP timeout in seconds                     |
| `--retries`  | Number of retries per file                  |
| `--dry-run`  | List files without downloading              |

---

## Output Structure

Example:

```
new_wine_pdfs/
├── 1986/
│   ├── NewWineMagazine_Issue_01_1986.pdf
│   └── ...
├── 1987/
│   └── ...
└── manifest.json
```

`manifest.json` contains:

* Source URL
* Output path
* Download status
* File size
* SHA256 checksum
* HTTP status

---

## Research Use

This script is designed for archival and research workflows, including:

* Offline document preservation
* Text extraction
* AI indexing / RAG pipelines
* Corpus analysis

---

## Responsible Use

Ensure that:

* You respect website terms of service
* You avoid excessive request rates
* You only download material you are legally permitted to archive

The script includes optional delay (`--sleep`) to reduce server load.

---

## Structure

* `bulk-downloader.py` – main script
* `README.md` – documentation

---

## License

MIT License. You are free to modify and distribute.
