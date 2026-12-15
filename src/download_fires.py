"""Download NASA FIRMS fire detections for Zimbabwe for one year.

Usage (from the project folder):
    .venv\\Scripts\\python.exe src\\download_fires.py
"""

from pathlib import Path

import requests

YEAR = 2023
COUNTRY = "Zimbabwe"

SOURCES = ["modis", "viirs-snpp"]

BASE_URL = "https://firms.modaps.eosdis.nasa.gov/data/country"

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"


def download(source: str) -> Path:
    url = f"{BASE_URL}/{source}/{YEAR}/{source}_{YEAR}_{COUNTRY}.csv"
    out_path = RAW_DIR / f"firms_{source}_{YEAR}_{COUNTRY.lower()}.csv"

    if out_path.exists():
        print(f"Already have {out_path.name}, skipping.")
        return out_path

    tmp_path = out_path.with_suffix(".csv.part")
    print(f"Downloading {url}")

    with requests.get(url, stream=True, timeout=(30, 300)) as response:
        response.raise_for_status()
        with open(tmp_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                f.write(chunk)

    tmp_path.replace(out_path)
    size_mb = out_path.stat().st_size / 1_000_000
    print(f"Saved {out_path.name} ({size_mb:.1f} MB)")
    return out_path


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for source in SOURCES:
        download(source)


if __name__ == "__main__":
    main()
