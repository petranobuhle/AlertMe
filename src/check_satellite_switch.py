"""One-off check: does the model still work when its fire data switches from S-NPP to NOAA-20?

The model was trained on VIIRS S-NPP fires; S-NPP's live feed ended on 2 Nov 2026, so live
forecasts use NOAA-20 (same VIIRS sensor, different satellite). We replay the validation years
as if the switch had happened on 2022-01-01:

    history before 2022 : S-NPP (as in real life: archive history + new satellite)
    2022-2023           : NOAA-20 science-quality data

and score the UNCHANGED model with the cut-offs stored in the model file. 2024-2025 are not used.

Also checks the live-data replacement for the `type` column: removing detections at known
static-source places (mines, factories) instead of using `type == 2`.

Usage: .venv\\Scripts\\python.exe src\\check_satellite_switch.py
Makes: reports/satellite_switch_2022_2023.csv
"""

import numpy as np
import pandas as pd

from build_weekly_table import count_fires, load_weather
from clean_fires import OUT_FILE as SNPP_FILE, PROJECT_DIR, clean_detections, static_source_boxes
from forecast import load_bundle, predict
from grid import load_grid
from live_data import fetch_fires
from normals import load_normals, normals_for_days
from features import make_weekly_rows

SWITCH = pd.Timestamp("2022-01-01")
LAST = pd.Timestamp("2023-12-31")  # end of validation years; nothing from 2024-2025
REPORT_FILE = PROJECT_DIR / "reports" / "satellite_switch_2022_2023.csv"


def score(name: str, probability, rows: pd.DataFrame, burned: np.ndarray, bundle: dict) -> dict:
    high = probability >= bundle["alert_cutoff"]
    quiet = rows[bundle["quiet_column"]].to_numpy() == 0
    watch = quiet & (probability >= bundle["watch_cutoff"])
    return {
        "scenario": name,
        "high_risk_alerts": int(high.sum()),
        "fire_weeks": int(burned.sum()),
        "caught": int((high & burned).sum()),
        "false_alarms": int((high & ~burned).sum()),
        "caught_%": 100 * (high & burned).sum() / burned.sum(),
        "alerts_correct_%": 100 * (high & burned).sum() / high.sum(),
        "watch_list": int(watch.sum()),
        "watch_correct_%": 100 * (watch & burned).sum() / max(watch.sum(), 1),
    }


def main() -> None:
    bundle = load_bundle()
    grid = load_grid()
    days = pd.date_range("2015-01-01", LAST, freq="D")

    print("1. NOAA-20 science-quality fires for 2022-2023 (cached after the first run)...")
    raw, _ = fetch_fires(SWITCH - pd.Timedelta(days=1), LAST)
    noaa = clean_detections(raw)  # has `type`, so cleaned exactly like the S-NPP training data
    noaa = noaa[(pd.to_datetime(noaa["date_local"]) >= SWITCH) & (pd.to_datetime(noaa["date_local"]) <= LAST)]

    snpp = pd.read_csv(SNPP_FILE, usecols=["latitude", "longitude", "date_local"])
    snpp_dates = pd.to_datetime(snpp["date_local"])
    snpp_recent = snpp[(snpp_dates >= SWITCH) & (snpp_dates <= LAST)]
    print(f"   clean detections 2022-2023: S-NPP {len(snpp_recent):,}   NOAA-20 {len(noaa):,} "
          f"({100 * len(noaa) / len(snpp_recent):.0f}% of S-NPP)")

    print("\n2. Static-source filter by location (what live data must use) vs by `type`:")
    no_type = raw.drop(columns="type")
    by_location = clean_detections(no_type, static_boxes=static_source_boxes(), verbose=False)
    by_type = clean_detections(raw, verbose=False)
    static = raw[raw["type"] == 2]
    from clean_fires import near_static_source
    caught_static = near_static_source(static["latitude"], static["longitude"], static_source_boxes()).mean()
    print(f"   kept by `type`: {len(by_type):,}   kept by location: {len(by_location):,} "
          f"({100 * (len(by_location) - len(by_type)) / len(by_type):+.2f}%)")
    print(f"   NOAA-20 static-source detections caught by the location filter: {100 * caught_static:.0f}%")

    print("\n3. Building validation rows (2022-2023 Mondays) for both scenarios...")
    weather, cell_ids = load_weather(days, verbose=False)
    weather_normal = normals_for_days(load_normals(cell_ids), cell_ids, days)
    mondays = pd.date_range("2022-01-03", LAST - pd.Timedelta(days=6), freq="W-MON")

    snpp_counts = count_fires(snpp, grid, days, verbose=False)
    switched = pd.concat([snpp[snpp_dates < SWITCH], noaa[["latitude", "longitude", "date_local"]]])
    switched_counts = count_fires(switched, grid, days, verbose=False)

    results = []
    snpp_rows = make_weekly_rows(days, snpp_counts, grid, weather, weather_normal, cell_ids, mondays)
    switch_rows = make_weekly_rows(days, switched_counts, grid, weather, weather_normal, cell_ids, mondays)
    p_snpp, p_switch = predict(bundle, snpp_rows), predict(bundle, switch_rows)
    burned_snpp = snpp_rows["fire_next_7d"].to_numpy() == 1
    burned_noaa = switch_rows["fire_next_7d"].to_numpy() == 1  # outcome as NOAA-20 sees it

    results.append(score("A. S-NPP in, S-NPP truth (validated setup)", p_snpp, snpp_rows, burned_snpp, bundle))
    results.append(score("B. NOAA-20 in, S-NPP truth (input change only)", p_switch, switch_rows, burned_snpp, bundle))
    results.append(score("C. NOAA-20 in, NOAA-20 truth (live reality)", p_switch, switch_rows, burned_noaa, bundle))

    report = pd.DataFrame(results).set_index("scenario")
    print("\n4. Results with the model's stored cut-offs:")
    print(report.round(1).to_string())
    REPORT_FILE.parent.mkdir(parents=True, exist_ok=True)
    report.to_csv(REPORT_FILE)
    print(f"\nSaved {REPORT_FILE.relative_to(PROJECT_DIR)}")


if __name__ == "__main__":
    main()
