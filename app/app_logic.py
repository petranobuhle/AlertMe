"""AlertMe website: plain logic with no Streamlit code, so it can be tested on its own."""

import hashlib
import hmac
import io
import json
import re
import tomllib
from pathlib import Path

import pandas as pd

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"
CONTENT_DIR = APP_DIR / "content"
ALERT_FILE = CONTENT_DIR / "alert_sn.toml"
# Farmer-facing text: alert_sn.toml (Shona, by Petra) and alert_en.toml (English). Menus stay in English.
LANGUAGES = {"sn": "Shona", "en": "English"}

NOTICE = "Test version. Do not use this to decide when to burn."
ROLES = ["Small-scale farmer", "AGRITEX extension officer", "EMA officer", "Other"]
UNDERSTOOD = ["Yes", "Partly", "No"]
WOULD_CHANGE = ["Yes", "Maybe", "No"]
LOCAL_TZ = "Africa/Harare"

RISK_ORDER = ["high", "medium", "low"]
RISK_LABELS = {"high": "High", "medium": "Medium", "low": "Low"}
# What each colour means, shown next to the colour everywhere (legend, map pop-ups, cards).
RISK_WORDS = {
    "high": "High: fire very likely",
    "medium": "Medium: be careful",
    "low": "Low risk: still follow the fire rules",
}
# Deep red, amber, natural green. Our model has 3 tested levels, so there is no "very high".
RISK_HEX = {"high": "#C83D32", "medium": "#F4C542", "low": "#75A843"}
RISK_TEXT = {"high": "#ffffff", "medium": "#3b2f00", "low": "#17260c"}  # readable text on each colour
RISK_COLOURS = {"high": [200, 61, 50, 220], "medium": [244, 197, 66, 215], "low": [117, 168, 67, 165]}
TOWN_COLOUR = [200, 200, 195, 140]  # town areas too small to hold an 11 km forecast square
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


def district_map(forecast: pd.DataFrame) -> dict:
    """District outlines (GeoJSON) coloured by each district's level, with what the tooltip shows."""
    shapes = json.loads((DATA_DIR / "districts.geojson").read_text())
    summary = district_summary(forecast).set_index("district")
    for feature in shapes["features"]:
        props = feature["properties"]
        if props["district"] in summary.index:
            row = summary.loc[props["district"]]
            props.update(level=RISK_LABELS[row["level"]], words=RISK_WORDS[row["level"]],
                         colour=RISK_COLOURS[row["level"]],
                         detail=f"{row['high']} high, {row['medium']} medium of {row['squares']} squares")
        else:
            props.update(level="Town", words="Town area", colour=TOWN_COLOUR,
                         detail="No 11 km forecast square here: see the district around it")
    return shapes


# Towns shown as labels on the map (lat, lon)
CITIES = pd.DataFrame([
    ("Harare", -17.83, 31.05), ("Bulawayo", -20.15, 28.58), ("Mutare", -18.97, 32.67),
    ("Gweru", -19.45, 29.82), ("Masvingo", -20.07, 30.83), ("Chinhoyi", -17.36, 30.20),
    ("Kadoma", -18.33, 29.92), ("Beitbridge", -22.22, 30.00), ("Hwange", -18.36, 26.50),
    ("Victoria Falls", -17.93, 25.83), ("Kariba", -16.52, 28.80), ("Chiredzi", -21.05, 31.67),
], columns=["name", "lat", "lon"])


def alerts_this_week(forecast: pd.DataFrame) -> pd.DataFrame:
    """Districts whose level is high or medium this week, highest first."""
    summary = district_summary(forecast)
    alerts = summary[summary["level"].isin(["high", "medium"])].copy()
    alerts["order"] = alerts["level"].map({"high": 0, "medium": 1})
    return alerts.sort_values(["order", "high", "medium"], ascending=[True, False, False]).drop(columns="order")


def district_counts(forecast: pd.DataFrame) -> dict:
    """How many districts are at each level this week."""
    levels = district_summary(forecast)["level"].value_counts()
    return {level: int(levels.get(level, 0)) for level in RISK_ORDER}


def change_text(now: int, before: int | None) -> str:
    """'↑ 2 from last week', '↓ 3 from last week', 'No change from last week' ('' if unknown)."""
    if before is None:
        return ""
    diff = now - before
    if diff == 0:
        return "No change from last week"
    return f"{'↑' if diff > 0 else '↓'} {abs(diff):,} from last week"


def national_weather(weather: pd.DataFrame) -> dict:
    """Average over all districts of last week's weather (each district counts once)."""
    return {column: float(weather[column].mean())
            for column in ["hottest_c", "humidity_pct", "wind_max_kmh", "rain_mm"]}


def part_of_day(hour: int) -> str:
    """morning before 12:00, afternoon before 17:00, evening after (Zimbabwe time)."""
    return "morning" if hour < 12 else "afternoon" if hour < 17 else "evening"


def load_detections(which: str) -> pd.DataFrame:
    """Each satellite fire seen last week (NASA FIRMS): date, time, lat, lon, district, province, confidence."""
    return pd.read_csv(DATA_DIR / f"detections_{which}.csv", keep_default_na=False)


def load_history() -> pd.DataFrame:
    """Every district's level for every forecast week we have (newest week first)."""
    history = pd.read_csv(DATA_DIR / "alert_history.csv", keep_default_na=False)
    return history.sort_values(["week_start", "high", "medium"], ascending=[False, False, False])


def week_end(week_start: str) -> str:
    return str((pd.Timestamp(week_start) + pd.Timedelta(days=6)).date())


def district_report(forecast: pd.DataFrame, weather: pd.DataFrame, info_week: dict) -> pd.DataFrame:
    """One row per district for the downloadable report: level, squares, fires and weather last week."""
    summary = district_summary(forecast)
    fires = forecast.groupby("district")["fires_last_week"].sum()
    report = summary.assign(
        week=f"{info_week['week_start']} to {info_week['week_end']}",
        risk=summary["level"].map(RISK_WORDS),
        fires_last_week=summary["district"].map(fires).astype(int),
    ).merge(weather, on="district", how="left")
    return report[["week", "district", "province", "risk", "high", "medium", "squares", "fires_last_week",
                   "hottest_c", "humidity_pct", "wind_max_kmh", "rain_mm"]].rename(columns={
        "high": "high_squares", "medium": "medium_squares", "squares": "all_squares"})


def to_csv(table: pd.DataFrame) -> bytes:
    return table.to_csv(index=False).encode("utf-8")


def load_weather(which: str) -> pd.DataFrame:
    """Weather last week per district (NASA POWER): hottest day, humidity, strongest wind, total rain."""
    return pd.read_csv(DATA_DIR / f"weather_{which}.csv", keep_default_na=False)


def fires_last_week(forecast: pd.DataFrame) -> dict:
    """Fires the satellite saw in the 7 days before the forecast week."""
    burned = forecast[forecast["fires_last_week"] > 0]
    by_district = burned.groupby("district")["fires_last_week"].sum().sort_values(ascending=False)
    return {"fires": int(forecast["fires_last_week"].sum()), "squares": len(burned),
            "districts": len(by_district), "by_district": by_district.rename("fires")}


def nice_week(start: str, end: str) -> str:
    """'2026-12-21', '2026-12-27' -> '21 – 27 Dec 2026'."""
    a, b = pd.Timestamp(start), pd.Timestamp(end)
    first = f"{a.day}" if a.month == b.month else f"{a.day} {a:%b}"
    return f"{first} – {b.day} {b:%b %Y}"


def nice_date(day: str) -> str:
    d = pd.Timestamp(day)
    return f"{d.day} {d:%b %Y}"


# --- alert text ----------------------------------------------------------------------------


class _KeepMissing(dict):
    def __missing__(self, key):
        return "{" + key + "}"


def load_alert(language: str = "sn") -> dict:
    """The alert text in Shona ("sn", the default) or English ("en")."""
    if language not in LANGUAGES:
        raise ValueError(f"unknown language {language}")
    return tomllib.loads((CONTENT_DIR / f"alert_{language}.toml").read_text(encoding="utf-8"))


def load_guidance() -> dict:
    """Fire-safety tips: tips_en (English) and tips_sn (Shona, empty until a Shona speaker writes them)."""
    return tomllib.loads((CONTENT_DIR / "guidance.toml").read_text(encoding="utf-8"))


def guidance_tips(language: str) -> tuple[list[dict], bool]:
    """Tips in the chosen language, and whether they really are in that language (else English is shown)."""
    guidance = load_guidance()
    tips = guidance.get(f"tips_{language}") or []
    return (tips, True) if tips else (guidance["tips_en"], language == "en")


def fill_alert(alert: dict, district: str, level: str | None) -> tuple[str, str]:
    """Title and message with {district} and {level} filled in (unknown placeholders are left as they are)."""
    return fill_text(alert, "title", district, level), fill_text(alert, "message", district, level)


def fill_text(alert: dict, part: str, district: str, level: str | None) -> str:
    """One part of the alert file (title, message, card_title, card_text, button) with the slots filled."""
    level_text = alert.get("levels", {}).get(level or "", "")
    return alert.get(part, "").format_map(_KeepMissing(district=district, level=level_text))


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


def account_key(user_id: str, salt: str) -> str:
    """Like tester_key, but for an account: the same code every time, without revealing who it is."""
    return hmac.new(salt.encode(), f"account|{user_id}".encode(), hashlib.sha256).hexdigest()[:16]


MIN_PASSWORD, MAX_PASSWORD = 8, 72  # Supabase uses bcrypt, which reads at most 72 bytes
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def email_errors(email: str) -> list[str]:
    email = email.strip()
    if not email:
        return ["Please enter your email address."]
    if len(email) > 254 or not EMAIL_PATTERN.match(email):
        return ["Please check your email address: it should look like name@example.com."]
    return []


def account_errors(name: str, role, district, email: str, password: str, password_again: str,
                   consent: bool) -> list[str]:
    errors = sign_in_errors(name, role, district, consent)
    errors = [e for e in errors if "consent" not in e]
    errors += email_errors(email)
    if len(password) < MIN_PASSWORD:
        errors.append(f"Please use a password of at least {MIN_PASSWORD} characters.")
    elif len(password.encode()) > MAX_PASSWORD:
        errors.append(f"Please use a password of at most {MAX_PASSWORD} characters.")
    elif password != password_again:
        errors.append("The two passwords are not the same.")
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
