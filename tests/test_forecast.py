"""Tests for the weekly forecast (src/forecast.py) and live-data cleaning.

Run from the project folder:  .venv\\Scripts\\python.exe -m pytest tests
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from clean_fires import _box_keys, clean_detections  # noqa: E402
from forecast import DataNotReady, check_freshness, predict  # noqa: E402

PROJECT = Path(__file__).resolve().parents[1]
MONDAY = pd.Timestamp("2026-12-28")


# --- freshness: fires to Sunday, weather to Friday -----------------------------------------


def test_fresh_data_passes():
    check_freshness(MONDAY, last_fire_day="2026-12-27", last_weather_day="2026-12-25")  # Sun, Fri


def test_weather_ending_thursday_refuses():
    with pytest.raises(DataNotReady, match="NASA POWER"):
        check_freshness(MONDAY, last_fire_day="2026-12-27", last_weather_day="2026-12-24")


def test_fires_ending_saturday_refuses():
    with pytest.raises(DataNotReady, match="FIRMS"):
        check_freshness(MONDAY, last_fire_day="2026-12-26", last_weather_day="2026-12-25")


# --- the model bundle ------------------------------------------------------------------------


class AlwaysHalf:
    def predict_proba(self, X):
        return np.column_stack([np.full(len(X), 0.5), np.full(len(X), 0.5)])


def test_predict_uses_stored_feature_list():
    bundle = {"features": ["b", "a"], "model": AlwaysHalf()}
    rows = pd.DataFrame({"a": [1.0], "b": [2.0], "extra": [3.0]})
    assert predict(bundle, rows)[0] == 0.5


def test_predict_refuses_missing_feature():
    bundle = {"features": ["a", "fires_7d"], "model": AlwaysHalf()}
    with pytest.raises(ValueError, match="missing model features"):
        predict(bundle, pd.DataFrame({"a": [1.0]}))


def test_predict_refuses_missing_values():
    bundle = {"features": ["a"], "model": AlwaysHalf()}
    with pytest.raises(ValueError, match="missing values"):
        predict(bundle, pd.DataFrame({"a": [np.nan]}))


# --- live data without a `type` column: static sources by location ---------------------------


def detections(lats, lons, with_type=None):
    table = pd.DataFrame({
        "latitude": lats, "longitude": lons, "confidence": "n",
        "acq_date": "2026-12-20", "acq_time": 1200,
    })
    if with_type is not None:
        table["type"] = with_type
    return table


HARARE = (-17.8312, 31.0452)  # inside Zimbabwe


def test_detection_at_static_source_is_removed():
    boxes = _box_keys([HARARE[0]], [HARARE[1]])
    live = detections([HARARE[0], -18.5], [HARARE[1], 30.0])
    clean = clean_detections(live, static_boxes=boxes, verbose=False)
    assert len(clean) == 1 and clean["latitude"].iloc[0] == -18.5


def test_detection_next_to_static_source_is_removed():
    boxes = _box_keys([HARARE[0]], [HARARE[1]])
    live = detections([HARARE[0] + 0.01], [HARARE[1]])  # one ~1 km box away
    assert clean_detections(live, static_boxes=boxes, verbose=False).empty


def test_live_data_needs_static_boxes():
    with pytest.raises(ValueError, match="static_boxes"):
        clean_detections(detections([HARARE[0]], [HARARE[1]]), verbose=False)


def test_mixed_rows_use_type_where_present():
    boxes = _box_keys([-19.0], [29.0])
    mixed = detections([-18.5, -18.6, -19.0], [30.0, 30.1, 29.0], with_type=[0, 2, np.nan])
    clean = clean_detections(mixed, static_boxes=boxes, verbose=False)
    assert clean["latitude"].tolist() == [-18.5]  # type 2 dropped by type; no-type row dropped by location


def test_local_time_is_utc_plus_two():
    clean = clean_detections(detections([-18.5], [30.0]), static_boxes=np.array([], dtype=np.int64), verbose=False)
    assert clean["datetime_local"].iloc[0].hour == 14


# --- training/serving skew: the forecast must build exactly the training table's features -----


@pytest.mark.skipif(not (PROJECT / "data" / "processed" / "weekly_table.parquet").exists(),
                    reason="needs the built data (run src/build_weekly_table.py)")
def test_forecast_rows_equal_training_rows():
    from features import FEATURE_COLUMNS
    from forecast import build_rows

    monday = pd.Timestamp("2023-09-11")
    rows = build_rows(monday, verbose=False).set_index("cell_id")[FEATURE_COLUMNS]
    table = pd.read_parquet(
        PROJECT / "data" / "processed" / "weekly_table.parquet", filters=[("week_start", "==", monday)]
    ).set_index("cell_id")[FEATURE_COLUMNS]
    pd.testing.assert_frame_equal(rows, table.loc[rows.index])


# --- monitoring: scoring last week's forecast ------------------------------------------------


def test_check_last_week_scores_previous_forecast(tmp_path, monkeypatch, capsys):
    import forecast as fc

    monkeypatch.setattr(fc, "FORECAST_DIR", tmp_path)
    last_week = pd.DataFrame({
        "cell_id": ["a", "b", "c"],
        "fires_7d": [5, 0, 0],  # last week's own inputs; must not be confused with the outcome
        "list": ["high_risk", "high_risk", ""],
    })
    last_week.to_csv(tmp_path / "forecast_2026-12-14.csv", index=False)
    this_week = pd.DataFrame({"cell_id": ["a", "b", "c"], "fires_7d": [2, 0, 1]})  # what burned Dec 14-20

    fc.check_last_week(this_week, pd.Timestamp("2026-12-21"))
    out = capsys.readouterr().out
    assert "2 squares burned" in out
    assert "high_risk             2 squares: 1 burned (50% correct), 1 false alarms" in out
    assert "on a list: 1 of 2" in out
