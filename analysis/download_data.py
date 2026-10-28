from __future__ import annotations

import hashlib
import shutil
import urllib.request
import zipfile
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_DIR / "data" / "raw"
ZIP_PATH = RAW_DIR / "online_retail_ii.zip"
WORKBOOK_PATH = RAW_DIR / "online_retail_II.xlsx"

DOWNLOAD_URL = "https://archive.ics.uci.edu/static/public/502/online%2Bretail%2Bii.zip"
EXPECTED_WORKBOOK_SHA256 = "bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file_handle:
        for chunk in iter(lambda: file_handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    if not ZIP_PATH.exists():
        print(f"Downloading {DOWNLOAD_URL}")
        with urllib.request.urlopen(DOWNLOAD_URL) as response, ZIP_PATH.open("wb") as output:
            shutil.copyfileobj(response, output)

    if not WORKBOOK_PATH.exists():
        with zipfile.ZipFile(ZIP_PATH) as archive:
            workbook_member = next(
                name for name in archive.namelist() if name.lower().endswith(".xlsx")
            )
            with archive.open(workbook_member) as source, WORKBOOK_PATH.open("wb") as output:
                shutil.copyfileobj(source, output)

    actual_hash = sha256(WORKBOOK_PATH)
    if actual_hash != EXPECTED_WORKBOOK_SHA256:
        raise RuntimeError(
            "Workbook checksum mismatch: "
            f"expected {EXPECTED_WORKBOOK_SHA256}, received {actual_hash}"
        )

    print(f"Ready: {WORKBOOK_PATH}")
    print(f"SHA-256: {actual_hash}")


if __name__ == "__main__":
    main()

