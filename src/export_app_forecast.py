"""Make the small forecast files the website reads (app/data/). Run on your computer after forecast.py.

The online app never runs the model: it only reads these files, so it stays fast and cheap,
and the model, NASA keys and raw data never need to be online.

It also writes, for each week shown:
    - weather last week per district (NASA POWER, Saturday to Friday before the forecast Monday,
      the same days the model used), and
    - fires seen by satellite last week per square (Monday to Sunday before the forecast),
    - each of those satellite detections (place, local time, confidence, district), checked to add up
      exactly to the per-square counts the model used,
and once:
    - alert history: every district's level for every 2026 forecast week we have, and simplified district boundaries for the map (geoBoundaries ADM2, CC BY 3.0 IGO).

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
from datetime import date as Date

import sys

import numpy as np
import pandas as pd

from clean_fires import PROJECT_DIR, clean_detections, static_source_boxes
from build_weekly_table import load_weather
from download_weather import WEATHER_DIR
from features import WEATHER_LAG_DAYS
from forecast import FORECAST_DIR, load_bundle
from grid import load_grid, square_index
from live_data import ARCHIVE_LAST_DAY, LIVE_FIRES_DIR, LIVE_SATELLITE, SWITCH_DATE

LIVE_WEATHER_DIR = PROJECT_DIR / "data" / "raw" / "live" / "weather"
DISTRICT_SHAPES = PROJECT_DIR / "data" / "raw" / "zimbabwe_adm2_simple.geojson"

APP_DATA = PROJECT_DIR / "app" / "data"
sys.path.insert(0, str(PROJECT_DIR / "app"))
from app_logic import district_summary  # noqa: E402  (same district rule as the website)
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
        "fires_last_week": forecast["fires_7d"].astype(int),
    })
    path = APP_DATA / f"forecast_{name}.csv"
    small.to_csv(path, index=False)
    week_start = pd.Timestamp(date)
    counts = small["risk"].value_counts().to_dict()
    print(f"  {path.relative_to(PROJECT_DIR)}: week of {date}, {len(small):,} squares, "
          f"high {counts.get('high', 0):,}, medium {counts.get('medium', 0):,} ({path.stat().st_size / 1000:.0f} KB)")
    weather_days = export_weather(forecast, week_start, name)
    export_detections(forecast, week_start, name)
    previous = previous_week(week_start, bundle)
    day = pd.Timedelta(days=1)
    return {"file": path.name, "week_start": str(week_start.date()),
            "week_end": str((week_start + 6 * day).date()),
            "fires_start": str((week_start - 7 * day).date()), "fires_end": str((week_start - day).date()),
            "weather_start": str(weather_days[0].date()), "weather_end": str(weather_days[-1].date()),
            "previous_week": previous}


def previous_week(week_start: pd.Timestamp, bundle: dict) -> dict | None:
    """Districts at each level and satellite fires one week earlier, for the "from last week" numbers."""
    path = FORECAST_DIR / f"forecast_{(week_start - pd.Timedelta(days=7)).date()}.csv"
    if not path.exists():
        print(f"  (no forecast for the week before {week_start.date()}: no 'from last week' numbers)")
        return None
    before = pd.read_csv(path, keep_default_na=False)
    before["risk"] = risk_levels(before["fire_probability"], bundle["alert_cutoff"], bundle["watch_cutoff"])
    levels = district_summary(before)["level"].value_counts()
    return {"week_start": str(before["week_start"].iloc[0]),
            "districts": {level: int(levels.get(level, 0)) for level in ["high", "medium", "low"]},
            "fires": int(before["fires_7d"].sum())}


def export_weather(forecast: pd.DataFrame, week_start: pd.Timestamp, name: str) -> pd.DatetimeIndex:
    """Weather last week per district: the 7 days up to the last day the model was allowed to see."""
    last = week_start - pd.Timedelta(days=1 + WEATHER_LAG_DAYS)  # Friday
    days = pd.date_range(last - pd.Timedelta(days=6), last, freq="D")
    folders = [WEATHER_DIR] + ([LIVE_WEATHER_DIR] if days[-1] > ARCHIVE_LAST_DAY else [])
    weather, cell_ids = load_weather(days, folders, verbose=False)
    for variable in ["T2M_MAX", "RH2M", "WS2M_MAX", "PRECTOTCORR"]:
        if pd.isna(weather[variable]).any():
            raise ValueError(f"weather {variable} missing for {days[0].date()}..{days[-1].date()}")

    # each square -> its weather square; a district's weather = average over its squares, per day
    squares = forecast[["cell_id", "district"]].merge(load_grid()[["cell_id", "weather_cell_id"]], on="cell_id")
    row = squares["weather_cell_id"].map({cell: i for i, cell in enumerate(cell_ids)}).to_numpy()
    rows = []
    for district, index in squares.groupby("district").indices.items():
        daily = {v: weather[v][row[index]].mean(axis=0) for v in ["T2M_MAX", "RH2M", "WS2M_MAX", "PRECTOTCORR"]}
        rows.append({
            "district": district,
            "hottest_c": round(float(daily["T2M_MAX"].max()), 1),
            "humidity_pct": round(float(daily["RH2M"].mean())),
            "wind_max_kmh": round(float(daily["WS2M_MAX"].max()) * 3.6),  # m/s -> km/h
            "rain_mm": round(float(daily["PRECTOTCORR"].sum()), 1),
        })
    path = APP_DATA / f"weather_{name}.csv"
    pd.DataFrame(rows).to_csv(path, index=False)
    print(f"  {path.relative_to(PROJECT_DIR)}: weather {days[0].date()} to {days[-1].date()}, {len(rows)} districts")
    return days


def last_week_detections(week_start: pd.Timestamp) -> pd.DataFrame:
    """Cleaned satellite detections from Monday to Sunday before the forecast (local dates).

    Reads only the FIRMS files forecast.py already saved (no internet). Science-quality (SP) files
    are used for days they cover, live (NRT) files for the rest, as in live_data.fetch_fires."""
    first, last = week_start - pd.Timedelta(days=7), week_start - pd.Timedelta(days=1)
    if first < SWITCH_DATE:
        raise ValueError("detections before the satellite switch are not exported")
    parts = []
    for path in sorted(LIVE_FIRES_DIR.glob(f"{LIVE_SATELLITE}_*.csv")):
        part = pd.read_csv(path)
        parts.append(part.assign(kind="SP" if "_SP_" in path.name else "NRT"))
    raw = pd.concat(parts, ignore_index=True)
    day = pd.to_datetime(raw["acq_date"])  # UTC days: keep one extra day each side for local time
    raw = raw[(day >= first - pd.Timedelta(days=1)) & (day <= last + pd.Timedelta(days=1))]
    sp_days = set(raw.loc[raw["kind"] == "SP", "acq_date"])
    raw = raw[(raw["kind"] == "SP") | ~raw["acq_date"].isin(sp_days)]
    raw = raw.drop_duplicates(["latitude", "longitude", "acq_date", "acq_time"]).drop(columns="kind")
    clean = clean_detections(raw, static_boxes=static_source_boxes(), verbose=False)
    local = pd.to_datetime(clean["date_local"])
    return clean[(local >= first) & (local <= last)]


def export_detections(forecast: pd.DataFrame, week_start: pd.Timestamp, name: str) -> None:
    """Each satellite fire of last week, with its district. Must match the model's counts exactly."""
    found = last_week_detections(week_start)
    grid = load_grid()
    rows, cols = square_index(found["latitude"], found["longitude"])
    cell = pd.Series(grid["cell_id"].to_numpy(), index=pd.MultiIndex.from_arrays([grid["row"], grid["col"]]))
    found = found.assign(cell_id=cell.reindex(pd.MultiIndex.from_arrays([rows, cols])).to_numpy())

    counted = found["cell_id"].value_counts()
    used = forecast.set_index("cell_id")["fires_7d"]
    used = used[used > 0]
    if not counted.sort_index().equals(used.astype(int).sort_index().rename("count")):
        raise ValueError(f"detections for {week_start.date()} don't match the forecast's fire counts")

    where = forecast.set_index("cell_id")[["district", "province"]]
    time_local = pd.to_datetime(found["datetime_local"].astype(str).str[:16])  # local time, as written
    small = pd.DataFrame({
        "date": time_local.dt.strftime("%Y-%m-%d"),
        "time": time_local.dt.strftime("%H:%M"),
        "lat": found["latitude"].round(3),
        "lon": found["longitude"].round(3),
        "district": found["cell_id"].map(where["district"]),
        "province": found["cell_id"].map(where["province"]),
        "confidence": found["confidence"].map({"h": "High", "n": "Nominal"}),
    }).sort_values(["date", "time", "district"])
    if small.isna().any().any():
        raise ValueError("a detection has no district or an unknown confidence")
    path = APP_DATA / f"detections_{name}.csv"
    small.to_csv(path, index=False)
    print(f"  {path.relative_to(PROJECT_DIR)}: {len(small):,} satellite detections ({path.stat().st_size / 1000:.0f} KB)")


def export_history(bundle: dict) -> None:
    """Every district's level for every 2026 forecast week we have (the alert history)."""
    rows = []
    for path in sorted(FORECAST_DIR.glob("forecast_2026-*.csv")):
        forecast = pd.read_csv(path, keep_default_na=False)
        forecast["risk"] = risk_levels(forecast["fire_probability"], bundle["alert_cutoff"], bundle["watch_cutoff"])
        summary = district_summary(forecast)
        fires = forecast.groupby("district")["fires_7d"].sum()
        summary["fires_last_week"] = summary["district"].map(fires).astype(int)
        summary.insert(0, "week_start", path.stem.removeprefix("forecast_"))
        rows.append(summary[["week_start", "district", "province", "level", "high", "medium", "squares",
                             "fires_last_week"]])
    history = pd.concat(rows, ignore_index=True)
    path = APP_DATA / "alert_history.csv"
    history.to_csv(path, index=False)
    print(f"  {path.relative_to(PROJECT_DIR)}: {history['week_start'].nunique()} forecast weeks")


def export_district_shapes() -> None:
    """District outlines for the map, made smaller: 3 decimals (~100 m) and very close points dropped."""
    shapes = json.loads(DISTRICT_SHAPES.read_text())
    features = []
    for feature in shapes["features"]:
        rings = []
        for ring in feature["geometry"]["coordinates"]:
            kept = []
            for lon, lat in ring:
                point = [round(lon, 3), round(lat, 3)]
                if not kept or abs(point[0] - kept[-1][0]) + abs(point[1] - kept[-1][1]) >= 0.01:
                    kept.append(point)
            if kept[-1] != kept[0]:
                kept.append(kept[0])
            if len(kept) >= 4:
                rings.append(kept)
        features.append({"type": "Feature", "properties": {"district": feature["properties"]["shapeName"]},
                         "geometry": {"type": "Polygon", "coordinates": rings}})
    path = APP_DATA / "districts.geojson"
    path.write_text(json.dumps({"type": "FeatureCollection", "features": features}, separators=(",", ":")))
    print(f"  {path.relative_to(PROJECT_DIR)}: {len(features)} district outlines ({path.stat().st_size / 1000:.0f} KB)")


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
        "generated": str(Date.today()),
    }
    (APP_DATA / "forecast_info.json").write_text(json.dumps(info, indent=2))

    districts = pd.read_csv(PROJECT_DIR / "data" / "processed" / "grid_admin.csv", keep_default_na=False)
    districts[["district", "province"]].drop_duplicates().sort_values(["province", "district"]).to_csv(
        APP_DATA / "districts.csv", index=False)
    export_district_shapes()
    export_history(bundle)
    print("  app/data/forecast_info.json, app/data/districts.csv")


if __name__ == "__main__":
    main()
