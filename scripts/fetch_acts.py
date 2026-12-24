"""Download the source PDFs into data/raw and check they are the exact files we parsed.

Run:  .venv/Scripts/python scripts/fetch_acts.py
"""

import hashlib
import sys
from pathlib import Path

import httpx

RAW = Path(__file__).resolve().parents[1] / "data/raw"

SOURCES = {
    # Gazette of India, 25 December 2023
    "bns-2023.pdf": ("https://egazette.gov.in/WriteReadData/2023/250883.pdf", "67c92f7869420685e6cdc29b1bdde19fff91312b10241b3ed3e1163c5399600b"),
    # India Code edition, hosted by IIT Kanpur. Includes amendments up to 2013.
    "ipc-1860.pdf": ("https://www.iitk.ac.in/gc/pdf/IPC_186045.pdf", "03565d4e0a4cfa4c7af8f0887c41b4b165634e5871b6cd73ff5addcb60fb3db1"),
}


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    for name, (url, expected) in SOURCES.items():
        path = RAW / name
        if not path.exists():
            print("downloading", name)
            reply = httpx.get(url, follow_redirects=True, timeout=120, headers={"User-Agent": "Mozilla/5.0"})
            reply.raise_for_status()
            if not reply.content.startswith(b"%PDF"):
                sys.exit(f"{url} did not return a PDF")
            path.write_bytes(reply.content)
        found = hashlib.sha256(path.read_bytes()).hexdigest()
        if found != expected:
            sys.exit(f"{name} is not the file this project was built on. Check the source.")
        print("ok", name)


if __name__ == "__main__":
    main()
