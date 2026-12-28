"""Fetch and validate the exact local speech models used by the demo."""

import argparse
import hashlib
import re
import shutil
import time
import urllib.request
from http.client import HTTPException
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / ".models"
WHISPER = "https://huggingface.co/Systran/faster-whisper-small/resolve/536b0662742c02347bc0e980a01041f333bce120/"
PIPER = "https://huggingface.co/rhasspy/piper-voices/resolve/main/"


def source(name):
    if name.startswith("whisper/"):
        return WHISPER + name.split("/", 1)[1]
    locale, speaker, quality = name.split(".", 1)[0].split("-")
    return f"{PIPER}{locale.split('_')[0]}/{locale}/{speaker}/{quality}/{name}"


def valid(path, expected):
    if not path.is_file():
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == expected


# Short ranges keep the biggest file resumable on connections with transfer limits.
CHUNK = 16 * 1024 * 1024
SIZES = {"whisper/model.bin": 483546902}


def download(name, digest):
    path = BASE / name
    path.parent.mkdir(exist_ok=True, parents=True)
    partial = path.with_suffix(path.suffix + ".part")
    total = SIZES.get(name)
    if partial.exists() and valid(partial, digest):
        partial.replace(path)
        return
    if partial.exists() and (not total or partial.stat().st_size >= total):
        partial.unlink()
    while True:
        offset = partial.stat().st_size if partial.exists() else 0
        end = min(total, offset + CHUNK) if total else None
        headers = {"Range": f"bytes={offset}-{end - 1}"} if total else {}
        for attempt in range(4):
            try:
                req = urllib.request.Request(source(name), headers=headers)
                with urllib.request.urlopen(req, timeout=240) as response:
                    if response.status == 206:
                        cr = re.fullmatch(
                            r"bytes (\d+)-(\d+)/(\d+)",
                            response.headers.get("Content-Range", ""),
                        )
                        if (
                            not cr
                            or not total
                            or tuple(map(int, cr.groups())) != (offset, end - 1, total)
                        ):
                            raise OSError("Unexpected range")
                        append = offset
                    elif response.status == 200:
                        append = 0
                    else:
                        raise OSError("Unexpected response")
                    with partial.open("r+b" if append else "wb") as stream:
                        stream.truncate(append)
                        stream.seek(append)
                        shutil.copyfileobj(response, stream, 1024 * 1024)
                    if response.status == 206 and partial.stat().st_size != end:
                        raise OSError("Short response")
                    if total and partial.stat().st_size < total:
                        if response.status == 200 and partial.stat().st_size <= offset:
                            raise OSError("Transfer did not advance")
                        print(
                            f"  {partial.stat().st_size:,} / {total:,} bytes",
                            flush=True,
                        )
                        break
                    if valid(partial, digest):
                        partial.replace(path)
                        return
                    raise SystemExit(
                        f"Checksum mismatch for {name}. The model was not installed. Check the source and rerun."
                    )
            except (OSError, HTTPException) as err:
                if attempt == 3:
                    raise SystemExit(
                        f"Failed to retrieve {name}: {err}. Rerun to resume."
                    ) from err
                time.sleep(attempt + 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--verify", action="store_true", help="Check files without using the network."
    )
    parser.add_argument(
        "--tests",
        action="store_true",
        help="Also install Rohan for synthesizing new test inputs.",
    )
    parser.add_argument(
        "--prompts-only",
        action="store_true",
        help="Fetch only speech output for the keypad demo.",
    )
    args = parser.parse_args()
    for row in (HERE / "models.sha256").read_text().splitlines():
        digest, name = row.split()
        if args.prompts_only and (name.startswith("whisper/") or "-rohan-" in name):
            continue
        if "-rohan-" in name and not args.tests:
            continue
        if not valid(BASE / name, digest):
            if args.verify:
                raise SystemExit(f"Missing or invalid {name}")
            print("Downloading", name, flush=True)
            download(name, digest)
        print("Verified", name, flush=True)


if __name__ == "__main__":
    main()