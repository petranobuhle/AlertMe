"""AlertMe website: plain logic with no Streamlit code, so it can be tested on its own."""

import hashlib
import hmac
import io
import json
import tomllib
from pathlib import Path

import pandas as pd

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"
ALERT_FILE = APP_DIR / "content" / "alert_sn.toml"

NOTICE = "Test version. Do not use this to decide when to burn."
ROLES = ["Small-scale farmer", "AGRITEX extension officer", "EMA officer", "Other"]
UNDERSTOOD = ["Yes", "Partly", "No"]
WOULD_CHANGE = ["Yes", "Maybe", "No"]
LOCAL_TZ = "Africa/Harare"

RISK_ORDER = ["high", "medium", "low"]
RISK_LABELS = {"high": "High", "medium": "Medium", "low": "Low"}
RISK_COLOURS = {"high": [200, 30, 30, 200], "medium": [245, 150, 30, 190], "low": [120, 175, 110, 70]}
DISTRICT_SHARE = 0.10  # district level: high if >= 10% of its squares are high; medium if >= 10% high+medium

MAX_NAME, MAX_TEXT = 100, 1000


# --- forecast ------------------------------------------------------------------------------


def load_info() -> dict:
    return json.loads((DATA_DIR / "forecast_info.json").read_text())


def load_forecast(which: str) -> pd.DataFrame:
    """which = 'latest' or 'example'."""
    return pd.read_csv(DATA_DIR / f"forecast_{which}.csv", keep_default_na=False)


def load_districts() -> pd.DataFrame:
    return pd.read_csv(DATA_DIR / "districts.csv", keep_default_na=False)


def square_polygons(forecast: pd.DataFrame, half: float = 0.05) -> pd.DataFrame:
    """Add map drawing columns: each ~11 km square as a polygon, coloured by risk."""
    out = forecast.copy()
    out["polygon"] = [
        [[lon - half, lat - half], [lon + half, lat - half], [lon + half, lat + half], [lon - half, lat + half]]
        for lat, lon in zip(out["lat"], out["lon"])
    ]
    out["colour"] = out["risk"].map(RISK_COLOURS)
    out["risk_label"] = out["risk"].map(RISK_LABELS)
    return out


def district_summary(forecast: pd.DataFrame) -> pd.DataFrame:
    """One row per district: number of squares at each level, and the district's overall level."""
    counts = pd.crosstab([forecast["district"], forecast["province"]], forecast["risk"])
    counts = counts.reindex(columns=RISK_ORDER, fill_value=0)
    total = counts.sum(axis=1)
    level = pd.Series("low", index=counts.index)
    level[(counts["high"] + counts["medium"]) / total >= DISTRICT_SHARE] = "medium"
    level[counts["high"] / total >= DISTRICT_SHARE] = "high"
    summary = counts.assign(squares=total, level=level).reset_index()
    return summary.sort_values(["high", "medium"], ascending=False).reset_index(drop=True)


def district_level(forecast: pd.DataFrame, district: str) -> str | None:
    summary = district_summary(forecast)
    match = summary[summary["district"] == district]
    return None if match.empty else match["level"].iloc[0]


# --- alert text ----------------------------------------------------------------------------


class _KeepMissing(dict):
    def __missing__(self, key):
        return "{" + key + "}"


def load_alert() -> dict:
    return tomllib.loads(ALERT_FILE.read_text(encoding="utf-8"))


def fill_alert(alert: dict, district: str, level: str | None) -> tuple[str, str]:
    """Title and message with {district} and {level} filled in (unknown placeholders are left as they are)."""
    level_text = alert.get("levels", {}).get(level or "", "")
    values = _KeepMissing(district=district, level=level_text)
    return alert.get("title", "").format_map(values), alert.get("message", "").format_map(values)


# --- testers -------------------------------------------------------------------------------


def tester_key(name: str, district: str, salt: str) -> str:
    """A code that is the same each time the same person signs in, but doesn't reveal their name.

    It's a keyed hash (HMAC) of name + district. Without the secret `salt`, nobody can work out
    names from the codes, so the dashboard and CSV can count unique testers without names.
    """
    text = f"{' '.join(name.lower().split())}|{district.lower()}"
    return hmac.new(salt.encode(), text.encode(), hashlib.sha256).hexdigest()[:16]


def sign_in_errors(name: str, role: str | None, district: str | None, consent: bool) -> list[str]:
    errors = []
    if not name.strip():
        errors.append("Please enter your name.")
    elif len(name.strip()) > MAX_NAME:
        errors.append(f"Please use at most {MAX_NAME} characters for your name.")
    if role not in ROLES:
        errors.append("Please choose your role.")
    if not district:
        errors.append("Please choose your district.")
    if not consent:
        errors.append("Please tick the consent box to continue.")
    return errors


def feedback_errors(understood, would_change, confusing: str, rating) -> list[str]:
    errors = []
    if understood not in UNDERSTOOD:
        errors.append("Please say whether you understood the alert.")
    if would_change not in WOULD_CHANGE:
        errors.append("Please say whether you would change how you clear land.")
    if len(confusing) > MAX_TEXT:
        errors.append(f"Please keep your comment under {MAX_TEXT} characters.")
    if rating not in [1, 2, 3, 4, 5]:
        errors.append("Please give a rating from 1 to 5.")
    return errors


# --- dashboard -----------------------------------------------------------------------------


def _local_dates(created_at: pd.Series) -> pd.Series:
    return pd.to_datetime(created_at, utc=True, format="ISO8601").dt.tz_convert(LOCAL_TZ).dt.date


def summarise(sign_ins: pd.DataFrame, visits: pd.DataFrame, feedback: pd.DataFrame) -> dict:
    understood = feedback["understood"].eq("Yes").mean() * 100 if len(feedback) else None
    rating = feedback["rating"].astype(float).mean() if len(feedback) else None
    return {
        "sign_ins": len(sign_ins),
        "unique_testers": sign_ins["tester_key"].nunique() if len(sign_ins) else 0,
        "feedback": len(feedback),
        "understood_%": understood,
        "average_rating": rating,
    }


def visits_per_day(visits: pd.DataFrame) -> pd.Series:
    if visits.empty:
        return pd.Series(dtype=int, name="visits")
    return visits.groupby(_local_dates(visits["created_at"])).size().rename("visits")


def testers_by(sign_ins: pd.DataFrame, column: str) -> pd.Series:
    """Unique testers per role or district (each person counted once, at their latest sign-in)."""
    if sign_ins.empty:
        return pd.Series(dtype=int, name="testers")
    latest = sign_ins.sort_values("created_at").drop_duplicates("tester_key", keep="last")
    return latest[column].value_counts().rename("testers")


def anonymised_csv(table: pd.DataFrame) -> bytes:
    """CSV of a table with names removed (testers appear only as their tester_key code)."""
    safe = table.drop(columns=[c for c in table.columns if c.lower() in {"name", "full_name"}])
    buffer = io.StringIO()
    safe.to_csv(buffer, index=False)
    return buffer.getvalue().encode("utf-8")
