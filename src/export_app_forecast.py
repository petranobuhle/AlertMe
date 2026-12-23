"""Make the small forecast files the website reads (app/data/). Run on your computer after forecast.py.

The online app never runs the model: it only reads these files, so it stays fast and cheap,
and the model, NASA keys and raw data never need to be online.

Risk levels use the model's validated cut-offs:
    high   : probability >= alert_cutoff (high-risk list; ~59-63% of these burned in tests)
    medium : probability >= watch_cutoff (watch-list level; ~29-33% burned in tests)
    low    : below that

Usage (from the project folder):
    .venv\\Scripts\\python.exe src\\export_app_forecast.py                   # newest forecast + 2026-09-14 example
    .venv\\Scripts\\python.exe src\\export_app_forecast.py --latest 2026-12-21 --example 2026-09-14
"""

import argparse
import json

import numpy as np
import pandas as pd

from clean_fires import PROJECT_DIR
from forecast import FORECAST_DIR, load_bundle

APP_DATA = PROJECT_DIR / "app" / "data"
EXAMPLE_DATE = "2026-09-14"


def risk_levels(probability: pd.Series, alert_cutoff: float, watch_cutoff: float) -> pd.Series:
    return pd.Series(
        np.select([probability >= alert_cutoff, probability >= watch_cutoff], ["high", "medium"], default="low"),
        index=probability.index,
    )


def export(date: str, name: str, bundle: dict) -> dict:
    forecast = pd.read_csv(FORECAST_DIR / f"forecast_{date}.csv", keep_default_na=False)
    small = pd.DataFrame({
        "lat": forecast["lat"].round(2),
        "lon": forecast["lon"].round(2),
        "district": forecast["district"],
        "province": forecast["province"],
        "probability": forecast["fire_probability"].round(2),
        "risk": risk_levels(forecast["fire_probability"], bundle["alert_cutoff"], bundle["watch_cutoff"]),
    })
    path = APP_DATA / f"forecast_{name}.csv"
    small.to_csv(path, index=False)
    week_start = pd.Timestamp(date)
    counts = small["risk"].value_counts().to_dict()
    print(f"  {path.relative_to(PROJECT_DIR)}: week of {date}, {len(small):,} squares, "
          f"high {counts.get('high', 0):,}, medium {counts.get('medium', 0):,} ({path.stat().st_size / 1000:.0f} KB)")
    return {"file": path.name, "week_start": str(week_start.date()),
            "week_end": str((week_start + pd.Timedelta(days=6)).date())}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--latest", help="forecast Monday to show as 'latest' (default: newest file)")
    parser.add_argument("--example", default=EXAMPLE_DATE, help="fire-season example Monday")
    args = parser.parse_args()
    latest = args.latest or sorted(FORECAST_DIR.glob("forecast_*.csv"))[-1].stem.removeprefix("forecast_")

    bundle = load_bundle()
    APP_DATA.mkdir(parents=True, exist_ok=True)
    print("Writing app files:")
    info = {
        "latest": export(latest, "latest", bundle),
        "example": export(args.example, "example", bundle) | {"label": "Example from fire season"},
        "model": bundle["name"],
        "cutoffs": {"high": round(bundle["alert_cutoff"], 3), "medium": round(bundle["watch_cutoff"], 3)},
        "tested_2024_2025": {"high_correct_%": 58.8, "fires_caught_%": 60.8, "watch_correct_%": 29.0},
        "generated": str(pd.Timestamp.today().date()),
    }
    (APP_DATA / "forecast_info.json").write_text(json.dumps(info, indent=2))

    districts = pd.read_csv(PROJECT_DIR / "data" / "processed" / "grid_admin.csv", keep_default_na=False)
    districts[["district", "province"]].drop_duplicates().sort_values(["province", "district"]).to_csv(
        APP_DATA / "districts.csv", index=False)
    print("  app/data/forecast_info.json, app/data/districts.csv")


if __name__ == "__main__":
    main()
