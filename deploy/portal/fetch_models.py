"""Build-time downloads for offline, same-origin patient speech recognition."""

import hashlib
import shutil
import time
import urllib.request
from http.client import HTTPException
from pathlib import Path

MODEL = "onnx-community/whisper-small"
REVISION = "36050c46d777d46dc4b5f43f6d90574fc38f8732"
ROOT = Path("whisper") / MODEL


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
