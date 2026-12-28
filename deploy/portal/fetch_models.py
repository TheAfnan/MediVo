"""Build-time downloads for server-side patient speech recognition."""

import hashlib
import shutil
import time
import urllib.request
from http.client import HTTPException
from pathlib import Path

MODEL = "ggerganov/whisper.cpp"
REVISION = "5359861c739e955e79d9a303bcbc70fb988958b1"
ROOT = Path(".models")


def fetch(name, digest):
    url = f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{name}"
    path = ROOT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(4):
        try:
            with (
                urllib.request.urlopen(url, timeout=240) as response,
                path.open("wb") as out,
            ):
                shutil.copyfileobj(response, out, 1024 * 1024)
            with path.open("rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                    raise OSError("Invalid checksum for " + name)
            print("Verified", name, flush=True)
            return
        except (OSError, HTTPException):
            if attempt == 3:
                raise
            time.sleep(2**attempt)


if __name__ == "__main__":
    for row in Path(__file__).with_name("whisper.sha256").read_text().splitlines():
        digest, name = row.split()
        fetch(name, digest)
