"""AlertMe weekly fire-risk forecast.

Run on (or after) a Monday. For every ~11 km square in Zimbabwe it gives the probability of a
fire in the coming Monday-Sunday, and writes two lists:

    high_risk        : probability >= the cut-off behind the validated alerts (63% correct on 2022-2023)
    first_fire_watch : squares with no fire in 28 days, probability >= the validated watch-list
                       cut-off (33% correct on 2022-2023)

Usage (from the project folder):
    .venv\\Scripts\\python.exe src\\forecast.py                  # the next Monday (today if Monday)
    .venv\\Scripts\\python.exe src\\forecast.py --date 2023-09-11  # any past Monday, for testing

Output: data/forecasts/forecast_<Monday>.csv

The features are built by the SAME make_weekly_rows() that built the training table, so the model
gets inputs made the same way as in training. The script stops with a clear message, rather than
writing a wrong forecast, if data is late or missing.
"""

import argparse
import sys

import joblib
import numpy as np
import pandas as pd

from admin_areas import load_admin
from build_weekly_table import count_fires, load_weather
from clean_fires import OUT_FILE as ARCHIVE_FIRES_FILE, PROJECT_DIR, clean_detections, static_source_boxes
from download_weather import WEATHER_DIR
from features import WEATHER_LAG_DAYS, make_weekly_rows
from grid import load_grid
from live_data import ARCHIVE_LAST_DAY, LIVE_SATELLITE, SWITCH_DATE, fetch_fires, fetch_weather
from normals import load_normals, normals_for_days

FIRST_DAY = pd.Timestamp("2015-01-01")  # same start as the training table (past-years features use all years)
MODEL_FILE = PROJECT_DIR / "models" / "random_forest.joblib"
FORECAST_DIR = PROJECT_DIR / "data" / "forecasts"


class DataNotReady(RuntimeError):
    """The data needed for this Monday isn't published yet."""


# ---------------------------------------------------------------------------------------------
# The model bundle saved by src/train_model.py
# ---------------------------------------------------------------------------------------------
def load_bundle(path=MODEL_FILE) -> dict:
    bundle = joblib.load(path)
    needed = {"name", "features", "model", "alert_cutoff", "watch_cutoff", "quiet_column"}
    missing = needed - set(bundle)
    if missing:
        raise ValueError(f"model file is missing {sorted(missing)}: re-run src/train_model.py")
    return bundle


def predict(bundle: dict, rows: pd.DataFrame) -> np.ndarray:
    """Fire probability per row, using exactly the model's stored feature list (names and order)."""
    features = bundle["features"]
    missing = [name for name in features if name not in rows.columns]
    if missing:
        raise ValueError(f"forecast rows are missing model features: {missing}")
    X = rows[features]
    if X.isna().any().any():
        bad = X.columns[X.isna().any()].tolist()
        raise ValueError(f"forecast rows have missing values in {bad}: check the input data")
    return bundle["model"].predict_proba(X)[:, 1]


# ---------------------------------------------------------------------------------------------
# Data checks
# ---------------------------------------------------------------------------------------------
def check_freshness(issue_date, last_fire_day, last_weather_day) -> None:
    """Fires must reach Sunday; weather must reach Friday (NASA POWER publishes ~2-3 days late)."""
    issue_date = pd.Timestamp(issue_date)
    need_fires = issue_date - pd.Timedelta(days=1)
    need_weather = issue_date - pd.Timedelta(days=1 + WEATHER_LAG_DAYS)
    if pd.Timestamp(last_fire_day) < need_fires:
        raise DataNotReady(f"fire data reaches {pd.Timestamp(last_fire_day).date()}, but this forecast needs up to "
                           f"{need_fires.date()} (Sunday). FIRMS hasn't published it yet; run again later.")
    if pd.Timestamp(last_weather_day) < need_weather:
        raise DataNotReady(f"weather reaches {pd.Timestamp(last_weather_day).date()}, but this forecast needs up to "
                           f"{need_weather.date()} (Friday). NASA POWER hasn't published it yet; run again later.")


def last_complete_day(weather: dict[str, np.ndarray], days: pd.DatetimeIndex) -> pd.Timestamp:
    """Last day on which every weather square has every variable."""
    complete = np.all([~np.isnan(values).any(axis=0) for values in weather.values()], axis=0)
    if not complete.any():
        raise DataNotReady("no complete weather days at all")
    return days[np.flatnonzero(complete)[-1]]


def fill_unused_weekend(weather: dict[str, np.ndarray], days: pd.DatetimeIndex, last_complete: pd.Timestamp) -> None:
    """Copy the last published day into the unpublished days after it (Saturday/Sunday).

    Features never use weather after Friday (WEATHER_LAG_DAYS), which tests/test_features.py
    checks; this fill only keeps features.py's 'no missing values' check happy.
    """
    last = days.get_loc(last_complete)
    if len(days) - 1 - last > WEATHER_LAG_DAYS:
        raise DataNotReady("weather is more than the allowed lag behind")
    for values in weather.values():
        values[:, last + 1:] = values[:, [last]]


# ---------------------------------------------------------------------------------------------
# Build this Monday's rows
# ---------------------------------------------------------------------------------------------
def gather_fires(issue_date: pd.Timestamp, grid, days, verbose=True) -> tuple[np.ndarray, pd.Timestamp]:
    """Fire counts [square, day] up to Sunday: archive (S-NPP) before SWITCH_DATE, live after."""
    archive = pd.read_csv(ARCHIVE_FIRES_FILE, usecols=["latitude", "longitude", "date_local"])
    archive = archive[pd.to_datetime(archive["date_local"]) < SWITCH_DATE]
    parts, last_fire_day = [archive], min(days[-1], ARCHIVE_LAST_DAY)

    if days[-1] >= SWITCH_DATE:
        if verbose:
            print(f"Fetching {LIVE_SATELLITE} fires from {SWITCH_DATE.date()}...")
        raw, firms_last = fetch_fires(SWITCH_DATE - pd.Timedelta(days=1), days[-1], verbose=verbose)
        live = clean_detections(raw, static_boxes=static_source_boxes(), verbose=verbose)
        local = pd.to_datetime(live["date_local"])
        parts.append(live.loc[(local >= SWITCH_DATE) & (local <= days[-1]), ["latitude", "longitude", "date_local"]])
        # FIRMS days are UTC; Zimbabwe is UTC+2, so a UTC day covers the local day up to 02:00 the next day
        last_fire_day = firms_last

    fires = pd.concat(parts, ignore_index=True)
    return count_fires(fires, grid, days, verbose=verbose), last_fire_day


def gather_weather(issue_date: pd.Timestamp, days, verbose=True):
    folders = [WEATHER_DIR]
    if days[-1] > ARCHIVE_LAST_DAY:
        if verbose:
            print("Fetching NASA POWER weather after the archive...")
        need_until = issue_date - pd.Timedelta(days=1 + WEATHER_LAG_DAYS)
        folders.append(fetch_weather(ARCHIVE_LAST_DAY + pd.Timedelta(days=1), days[-1], need_until, verbose=verbose))
    weather, cell_ids = load_weather(days, folders, verbose=verbose)
    last_weather_day = last_complete_day(weather, days)
    return weather, cell_ids, last_weather_day


def build_rows(issue_date, verbose: bool = True) -> pd.DataFrame:
    """One feature row per square for this Monday, exactly as in the training table."""
    issue_date = pd.Timestamp(issue_date)
    if issue_date.day_of_week != 0:
        raise ValueError(f"{issue_date.date()} is not a Monday")
    days = pd.date_range(FIRST_DAY, issue_date - pd.Timedelta(days=1), freq="D")
    grid = load_grid()

    fire_counts, last_fire_day = gather_fires(issue_date, grid, days, verbose)
    weather, cell_ids, last_weather_day = gather_weather(issue_date, days, verbose)
    check_freshness(issue_date, last_fire_day, last_weather_day)
    fill_unused_weekend(weather, days, last_weather_day)
    if verbose:
        print(f"Data OK: fires up to {min(last_fire_day, days[-1]).date()}, weather up to {last_weather_day.date()}")

    weather_normal = normals_for_days(load_normals(cell_ids), cell_ids, days)
    rows = make_weekly_rows(days, fire_counts, grid, weather, weather_normal, cell_ids, pd.DatetimeIndex([issue_date]))
    return rows.drop(columns=["fires_next_7d", "fire_next_7d"])  # the future isn't known yet


# ---------------------------------------------------------------------------------------------
# Lists, monitoring, output
# ---------------------------------------------------------------------------------------------
def make_forecast(rows: pd.DataFrame, bundle: dict) -> pd.DataFrame:
    probability = predict(bundle, rows)
    quiet = rows[bundle["quiet_column"]].to_numpy() == 0
    high = probability >= bundle["alert_cutoff"]
    watch = quiet & (probability >= bundle["watch_cutoff"]) & ~high

    forecast = rows[["cell_id", "week_start", "lat", "lon", "fires_7d", "fires_28d"]].copy()
    forecast["fire_probability"] = probability.round(4)
    forecast["list"] = np.select([high, watch], ["high_risk", "first_fire_watch"], default="")
    forecast = forecast.merge(load_admin(), on="cell_id", how="left")
    forecast["model"] = bundle["name"]
    return forecast.sort_values("fire_probability", ascending=False).reset_index(drop=True)


def check_last_week(forecast: pd.DataFrame, issue_date: pd.Timestamp) -> None:
    """Score last week's forecast now that we know where it burned (this week's fires_7d)."""
    path = FORECAST_DIR / f"forecast_{(issue_date - pd.Timedelta(days=7)).date()}.csv"
    if not path.exists():
        print("\nLast week's forecast: no file to check.")
        return
    # this Monday's fires_7d = fires during last week's forecast week, i.e. what really happened
    outcome = forecast[["cell_id", "fires_7d"]].rename(columns={"fires_7d": "fires_that_week"})
    last = pd.read_csv(path, keep_default_na=False).merge(outcome, on="cell_id")
    burned = last["fires_that_week"] > 0
    print(f"\nLast week's forecast vs what happened ({burned.sum():,} squares burned):")
    for name in ["high_risk", "first_fire_watch"]:
        listed = last["list"] == name
        if listed.any():
            print(f"  {name:<17} {listed.sum():>5,} squares: {(listed & burned).sum():,} burned "
                  f"({100 * (listed & burned).sum() / listed.sum():.0f}% correct), "
                  f"{(listed & ~burned).sum():,} false alarms")
    caught = burned & last["list"].ne("")
    print(f"  burned squares that were on a list: {caught.sum():,} of {burned.sum():,}")


def summarise(forecast: pd.DataFrame, bundle: dict) -> None:
    v = bundle.get("validated", {})
    print(f"\nForecast for {forecast['week_start'].iloc[0].date()} (Mon) to "
          f"{(forecast['week_start'].iloc[0] + pd.Timedelta(days=6)).date()} (Sun), model: {bundle['name']}")
    for name, correct in [("high_risk", v.get("high_risk_correct_%")), ("first_fire_watch", v.get("watch_correct_%"))]:
        n = (forecast["list"] == name).sum()
        note = f" (on 2022-2023 about {correct:.0f}% of these had a fire)" if correct is not None else ""
        print(f"  {name:<17} {n:>5,} squares{note}")
    listed = forecast[forecast["list"] != ""]
    if len(listed):
        by_province = listed.pivot_table(index="province", columns="list", values="cell_id", aggfunc="count", fill_value=0)
        print("\nSquares on a list, by province:")
        print(by_province.sort_values(by_province.columns[0], ascending=False).to_string())
        print("\nTop districts:")
        print(listed.groupby(["province", "district"]).size().sort_values(ascending=False).head(10).to_string())


def next_monday(today: pd.Timestamp) -> pd.Timestamp:
    return today + pd.Timedelta(days=(7 - today.day_of_week) % 7)


def main() -> None:
    parser = argparse.ArgumentParser(description="AlertMe weekly fire-risk forecast")
    parser.add_argument("--date", help="Monday to forecast (YYYY-MM-DD). Default: the next Monday.")
    args = parser.parse_args()
    issue_date = pd.Timestamp(args.date) if args.date else next_monday(pd.Timestamp.today().normalize())

    bundle = load_bundle()
    print(f"Model: {bundle['name']} ({len(bundle['features'])} features). Forecast Monday: {issue_date.date()}")
    try:
        rows = build_rows(issue_date)
    except DataNotReady as reason:
        print(f"\nNOT READY: {reason}")
        sys.exit(2)

    forecast = make_forecast(rows, bundle)
    FORECAST_DIR.mkdir(parents=True, exist_ok=True)
    out = FORECAST_DIR / f"forecast_{issue_date.date()}.csv"
    forecast.to_csv(out, index=False)
    summarise(forecast, bundle)
    check_last_week(forecast, issue_date)
    print(f"\nSaved {out.relative_to(PROJECT_DIR)}")


if __name__ == "__main__":
    main()
