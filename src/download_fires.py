"""Download NASA FIRMS fire detections for Zimbabwe for several years.

Usage (from the project folder):
    .venv\\Scripts\\python.exe src\\download_fires.py

Files that are already downloaded are skipped, so if anything fails you can
simply run the script again and it continues where it stopped.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

YEARS = range(2015, 2026)  # 2015 up to and including 2025
COUNTRY = "Zimbabwe"

SOURCES = ["modis", "viirs-snpp"]

BASE_URL = "https://firms.modaps.eosdis.nasa.gov/data/country"

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"

PARALLEL_DOWNLOADS = 4  # NASA's server is slow per file, so fetch a few at once


def download(source: str, year: int) -> Path:
    url = f"{BASE_URL}/{source}/{year}/{source}_{year}_{COUNTRY}.csv"
    out_path = RAW_DIR / f"firms_{source}_{year}_{COUNTRY.lower()}.csv"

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
    jobs = [(source, year) for year in YEARS for source in SOURCES]
    failed = []

    with ThreadPoolExecutor(max_workers=PARALLEL_DOWNLOADS) as pool:
        futures = {pool.submit(download, source, year): (source, year) for source, year in jobs}
        for future in as_completed(futures):
            source, year = futures[future]
            try:
                future.result()
            except Exception as error:
                print(f"FAILED {source} {year}: {error}")
                failed.append((source, year))

    print(f"\nDone: {len(jobs) - len(failed)} of {len(jobs)} files downloaded.")
    if failed:
        print("Run the script again to retry:", ", ".join(f"{s} {y}" for s, y in sorted(failed)))


if __name__ == "__main__":
    main()
