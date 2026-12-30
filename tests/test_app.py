"""Tests for the AlertMe website (app/). Nothing here talks to the real Supabase.

Run from the project folder:  .venv\\Scripts\\python.exe -m pytest tests
"""

import re
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

PROJECT = Path(__file__).resolve().parents[1]
APP = PROJECT / "app"
sys.path.insert(0, str(APP))
import app_logic as logic  # noqa: E402
import app_storage  # noqa: E402

from streamlit.testing.v1 import AppTest  # noqa: E402

SQL = (APP / "supabase_schema.sql").read_text()


@pytest.fixture(autouse=True)
def empty_memory():
    app_storage.MEMORY.rows = {table: [] for table in app_storage.TABLES}
    app_storage.MEMORY_AUTH.users = {}


# --- forecast files the app reads --------------------------------------------------------------


@pytest.mark.parametrize("which", ["latest", "example"])
def test_forecast_files_are_small_and_complete(which):
    path = APP / "data" / f"forecast_{which}.csv"
    assert path.stat().st_size < 500_000
    forecast = logic.load_forecast(which)
    assert list(forecast.columns) == ["lat", "lon", "district", "province", "probability", "risk", "fires_last_week"]
    assert len(forecast) == 3518 and set(forecast["risk"]) <= set(logic.RISK_ORDER)
    assert (forecast["district"] != "").all()


def test_example_is_september_fire_season():
    info = logic.load_info()
    assert info["example"]["week_start"].startswith("2026-09")
    assert info["example"]["label"] == "Example from fire season"
    assert (logic.load_forecast("example")["risk"] == "high").sum() > 100


def test_district_level_rule():
    forecast = pd.DataFrame({
        "district": ["A"] * 10 + ["B"] * 10 + ["C"] * 10, "province": ["P"] * 30,
        "risk": ["high"] + ["low"] * 9 + ["medium"] + ["low"] * 9 + ["low"] * 10,
    })
    assert logic.district_level(forecast, "A") == "high"  # 10% high
    assert logic.district_level(forecast, "B") == "medium"  # 10% high+medium
    assert logic.district_level(forecast, "C") == "low"
    assert logic.district_level(forecast, "nowhere") is None


def test_squares_drawn_as_0_1_degree_polygons():
    squares = logic.square_polygons(pd.DataFrame({"lat": [-18.05], "lon": [31.05], "risk": ["high"]}))
    assert squares["polygon"][0][0] == pytest.approx([31.0, -18.1])
    assert squares["polygon"][0][2] == pytest.approx([31.1, -18.0])
    assert squares["colour"][0] == logic.RISK_COLOURS["high"]


def test_district_map_colours_every_district_and_greys_towns():
    forecast = logic.load_forecast("example")
    shapes = logic.district_map(forecast)
    assert (APP / "data" / "districts.geojson").stat().st_size < 400_000
    props = [f["properties"] for f in shapes["features"]]
    named = {p["district"] for p in props if p["level"] != "Town"}
    assert named == set(logic.load_districts()["district"])  # every sign-in district is on the map
    levels = {p["district"]: p["level"] for p in props}
    summary = logic.district_summary(forecast).set_index("district")
    assert all(levels[d] == logic.RISK_LABELS[summary.loc[d, "level"]] for d in named)
    assert all(p["colour"] == logic.TOWN_COLOUR for p in props if p["level"] == "Town")


@pytest.mark.parametrize("which", ["latest", "example"])
def test_weather_files_cover_every_district_with_sensible_values(which):
    weather = logic.load_weather(which)
    assert set(weather["district"]) == set(logic.load_districts()["district"])
    assert weather["hottest_c"].between(5, 50).all() and weather["humidity_pct"].between(0, 100).all()
    assert (weather["wind_max_kmh"] >= 0).all() and (weather["rain_mm"] >= 0).all()
    info = logic.load_info()[which]
    # the weather week ends on the Friday before the forecast Monday (the last day the model saw)
    assert pd.Timestamp(info["weather_end"]) == pd.Timestamp(info["week_start"]) - pd.Timedelta(days=3)


def test_fires_last_week_summary():
    forecast = pd.DataFrame({"district": ["A", "A", "B", "C"], "fires_last_week": [3, 0, 5, 0]})
    fires = logic.fires_last_week(forecast)
    assert (fires["fires"], fires["squares"], fires["districts"]) == (8, 2, 2)
    assert fires["by_district"].index[0] == "B"


def test_alerts_this_week_lists_high_before_medium():
    forecast = pd.DataFrame({
        "district": ["A"] * 10 + ["B"] * 10 + ["C"] * 10, "province": ["P"] * 30,
        "risk": ["medium"] * 5 + ["low"] * 5 + ["high"] + ["low"] * 9 + ["low"] * 10,
    })
    assert logic.alerts_this_week(forecast)["district"].tolist() == ["B", "A"]


def test_nice_dates():
    assert logic.nice_week("2026-12-21", "2026-12-27") == "21 \u2013 27 Dec 2026"
    assert logic.nice_week("2026-09-28", "2026-10-04") == "28 Sep \u2013 4 Oct 2026"
    assert logic.nice_date("2026-12-23") == "23 Dec 2026"


def test_risk_words_and_never_safer_to_burn():
    assert logic.RISK_WORDS["low"] == "Low risk: still follow the fire rules"
    assert set(logic.RISK_WORDS) == set(logic.RISK_HEX) == set(logic.RISK_ORDER)
    for path in list(APP.rglob("*.py")) + list(APP.rglob("*.toml")) + list(APP.rglob("*.md")):
        assert "safer to burn" not in path.read_text(encoding="utf-8").lower(), path


def test_design_numbers_and_features_were_not_copied():
    # the design picture's made-up dates, numbers and features we have no data for
    copied = ["26 Dec", "1 Jan", "Last 24 hours", "Report a Fire", "Teerera", "32°C", "Good morning, Farmer",
              "+5 from yesterday", "7-Day Fire Risk Forecast",
              # second design picture: a 4th level, made-up weather and 24-hour fires
              "Very High", "Mostly sunny", "Feels like", "(24h)", "Highfield", "Chikomba District"]
    for path in list(APP.rglob("*.py")) + list(APP.rglob("*.toml")):
        text = path.read_text(encoding="utf-8")
        assert not [c for c in copied if c in text], path


def test_only_our_own_small_pictures():
    import app_home
    import app_ui
    pictures = [p for p in APP.rglob("*") if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}]
    folder = APP / "static" / "images"
    assert sorted(p.name for p in pictures) == sorted(f"{name}.webp" for name in app_ui.PICTURES)
    assert all(p.parent == folder and p.stat().st_size < 250_000 for p in pictures)  # fast on slow phones
    assert all(len(alt) > 20 and alt.startswith("Illustration") for alt in app_ui.PICTURES.values())
    assert len(app_ui.CSS.encode()) < 30_000  # no pictures hidden inside the style sheet
    for path in APP.rglob("*.py"):
        assert not re.search(r"https?://\S+\.(png|jpe?g|webp|gif)", path.read_text(encoding="utf-8")), path
    assert "enableStaticServing = true" in (PROJECT / ".streamlit" / "config.toml").read_text()


def test_website_pictures_are_not_ignored_by_git():
    # .gitignore once had "images/", which also hid app/static/images: the site went online without pictures
    pictures = [str(p.relative_to(PROJECT)) for p in (APP / "static").rglob("*") if p.is_file()]
    ignored = subprocess.run(["git", "check-ignore", *pictures], cwd=PROJECT, capture_output=True, text=True)
    assert pictures and ignored.stdout.strip() == "", ignored.stdout


def test_contact_email_and_copyright_are_shown_and_no_placeholders_left():
    import app_ui as ui
    for path in list(APP.rglob("*.py")) + list(APP.rglob("*.md")):
        assert "[CONTACT DETAILS]" not in path.read_text(encoding="utf-8"), path
    at = public_app()
    page = " ".join(m.value for m in at.markdown)
    assert ui.CONTACT_LINK in page and ui.COPYRIGHT in page  # homepage footer
    at.button(key="nav_sign_in").click().run()
    assert ui.COPYRIGHT in " ".join(m.value for m in at.markdown)  # sign-in page
    at = sign_in(public_app())
    assert any(ui.COPYRIGHT in m.value for m in at.sidebar.markdown)  # every signed-in page


def test_no_emojis_in_the_website():
    emoji = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]")
    for path in list(APP.rglob("*.py")) + list(APP.rglob("*.toml")):
        lines = [n for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1) if emoji.search(line)]
        assert not lines, (path, lines)


def _contrast(a: str, b: str) -> float:
    def lum(hex_colour):
        channels = [int(hex_colour.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        r, g, b = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    light, dark = sorted([lum(a), lum(b)], reverse=True)
    return (light + 0.05) / (dark + 0.05)


def test_colours_are_readable():
    import app_ui
    assert _contrast("#ffffff", app_ui.BUTTON) >= 4.5  # white text on burnt-orange buttons
    assert _contrast("#ffffff", app_ui.FOREST) >= 4.5  # menu text
    assert _contrast("#ffffff", app_ui.GREEN_2) >= 4.5  # active menu item
    assert _contrast(app_ui.INK, app_ui.PAGE) >= 4.5
    assert _contrast(app_ui.MUTED, app_ui.PAGE) >= 4.5
    for level in logic.RISK_ORDER:  # risk pills: text on its risk colour
        assert _contrast(logic.RISK_TEXT[level], logic.RISK_HEX[level]) >= 4.5, level


def test_every_menu_item_opens_a_real_page():
    import app_ui
    for file, label, phone, _icon in app_ui.NAV:
        assert (APP / file).exists(), file
    labels = [label for _f, label, _p, _i in app_ui.NAV]
    assert len(labels) == len(set(labels))  # the router finds the current page by its label
    assert [p for *_x, p, _i in app_ui.NAV if p] == ["Home", "Map", "Alerts", "Guidance", "More"]


def test_district_counts_and_change_from_last_week():
    counts = logic.district_counts(logic.load_forecast("latest"))
    assert sum(counts.values()) == len(logic.load_districts())
    assert logic.change_text(3, 1) == "\u2191 2 from last week"
    assert logic.change_text(1, 4) == "\u2193 3 from last week"
    assert logic.change_text(5, 5) == "No change from last week"
    assert logic.change_text(5, None) == ""
    previous = logic.load_info()["latest"]["previous_week"]
    assert previous["week_start"] == "2026-12-14" and sum(previous["districts"].values()) == sum(counts.values())


def test_greeting_by_time_of_day_and_shona_greetings_exist():
    assert [logic.part_of_day(h) for h in (6, 11, 12, 16, 17, 22)] == [
        "morning", "morning", "afternoon", "afternoon", "evening", "evening"]
    greeting = logic.load_alert()["greeting"]
    assert all(greeting[part] for part in ["morning", "afternoon", "evening", "subtitle"])


def test_national_weather_is_the_district_average():
    weather = pd.DataFrame({"district": ["A", "B"], "hottest_c": [30, 40], "humidity_pct": [20, 40],
                            "wind_max_kmh": [10, 20], "rain_mm": [0, 4]})
    assert logic.national_weather(weather) == {"hottest_c": 35, "humidity_pct": 30, "wind_max_kmh": 15, "rain_mm": 2}


# --- alert text ----------------------------------------------------------------------------------


def test_alert_fills_district_and_level():
    alert = {"title": "Moto: {district}", "message": "Njodzi {level} {unknown}", "levels": {"high": "HURU"}}
    title, message = logic.fill_alert(alert, "Makoni", "high")
    assert title == "Moto: Makoni"
    assert message == "Njodzi HURU {unknown}"  # unknown placeholders stay visible instead of crashing


@pytest.mark.parametrize("language", ["sn", "en"])
def test_alert_file_loads_and_has_all_levels(language):
    alert = logic.load_alert(language)
    assert {"title", "message", "levels", "card_title", "card_text", "button", "greeting"} <= set(alert)
    assert set(alert["levels"]) == {"high", "medium", "low"}
    assert "Do not use it to decide when to burn" in alert["message"] or language == "sn"


def test_shona_is_the_default_and_unknown_languages_are_refused():
    assert logic.load_alert() == logic.load_alert("sn")
    with pytest.raises(ValueError):
        logic.load_alert("fr")


def test_guidance_falls_back_to_english_until_shona_tips_are_written():
    tips_en, really_en = logic.guidance_tips("en")
    assert really_en and len(tips_en) >= 4 and all(tip["title"] and tip["text"] for tip in tips_en)
    tips, really_shona = logic.guidance_tips("sn")
    if not logic.load_guidance()["tips_sn"]:
        assert tips == tips_en and not really_shona  # shown in English, and the page says so


# --- satellite detections, alert history and reports ---------------------------------------------


@pytest.mark.parametrize("which", ["latest", "example"])
def test_detections_add_up_to_the_forecasts_fire_counts(which):
    detections = logic.load_detections(which)
    forecast = logic.load_forecast(which)
    assert list(detections.columns) == ["date", "time", "lat", "lon", "district", "province", "confidence"]
    assert len(detections) == forecast["fires_last_week"].sum()
    assert set(detections["confidence"]) <= {"High", "Nominal"}
    week = logic.load_info()[which]
    assert detections["date"].between(week["fires_start"], week["fires_end"]).all()
    by_district = detections.groupby("district").size()
    assert (by_district == logic.fires_last_week(forecast)["by_district"].reindex(by_district.index)).all()
    assert (APP / "data" / f"detections_{which}.csv").stat().st_size < 500_000


def test_alert_history_has_every_district_each_week_and_includes_the_weeks_shown():
    history = logic.load_history()
    districts = len(logic.load_districts())
    assert (history.groupby("week_start").size() == districts).all()
    info = logic.load_info()
    assert {info["latest"]["week_start"], info["example"]["week_start"]} <= set(history["week_start"])
    latest = history[history["week_start"] == info["latest"]["week_start"]]
    assert dict(latest["level"].value_counts()) == {
        k: v for k, v in logic.district_counts(logic.load_forecast("latest")).items() if v}


def test_district_report_has_one_row_per_district_with_words():
    info = logic.load_info()["latest"]
    report = logic.district_report(logic.load_forecast("latest"), logic.load_weather("latest"), info)
    assert len(report) == len(logic.load_districts())
    assert set(report["risk"]) <= set(logic.RISK_WORDS.values())
    assert report["hottest_c"].notna().all()
    assert b"district" in logic.to_csv(report)[:200]


# --- testers and privacy -------------------------------------------------------------------------


def test_tester_key_same_person_same_code_without_the_name():
    a = logic.tester_key("Tendai  Moyo", "Makoni", "salt-1")
    assert a == logic.tester_key("tendai moyo", "makoni", "salt-1")
    assert a != logic.tester_key("Tendai Moyo", "Makoni", "salt-2")  # depends on the secret salt
    assert a != logic.tester_key("Tendai Moyo", "Mutare", "salt-1")
    assert len(a) == 16 and "tendai" not in a.lower()


def test_sign_in_needs_consent_and_all_fields():
    assert logic.sign_in_errors("Tendai", "Other", "Makoni", True) == []
    assert any("consent" in e for e in logic.sign_in_errors("Tendai", "Other", "Makoni", False))
    assert len(logic.sign_in_errors(" ", None, None, False)) == 4


def test_feedback_checks():
    assert logic.feedback_errors("Yes", "Maybe", "", 4) == []
    assert len(logic.feedback_errors(None, None, "x" * 1001, None)) == 4


def test_anonymised_csv_has_no_names():
    table = pd.DataFrame({"tester_key": ["abc"], "name": ["Tendai Moyo"], "district": ["Makoni"]})
    csv = logic.anonymised_csv(table).decode()
    assert "Tendai" not in csv and "name" not in csv.splitlines()[0].split(",")
    assert "abc" in csv and "Makoni" in csv


# --- dashboard numbers ---------------------------------------------------------------------------


def test_dashboard_numbers():
    sign_ins = pd.DataFrame({
        "created_at": ["2026-12-20T08:00:00+00:00", "2026-12-21T08:00:00+00:00", "2026-12-21T09:00:00+00:00"],
        "tester_key": ["k1", "k1", "k2"], "role": ["EMA officer", "EMA officer", "Other"],
        "district": ["Makoni", "Makoni", "Hurungwe"],
    })
    feedback = pd.DataFrame({"understood": ["Yes", "No", "Yes", "Partly"], "rating": [5, 2, 4, 3]})
    visits = pd.DataFrame({"created_at": ["2026-12-20T21:30:00+00:00", "2026-12-20T23:30:00+00:00"]})
    numbers = logic.summarise(sign_ins, visits, feedback)
    assert numbers["sign_ins"] == 3 and numbers["unique_testers"] == 2
    assert numbers["understood_%"] == 50 and numbers["average_rating"] == 3.5
    per_day = logic.visits_per_day(visits)  # 23:30 UTC is already the next day in Zimbabwe
    assert per_day.to_dict() == {pd.Timestamp("2026-12-20").date(): 1, pd.Timestamp("2026-12-21").date(): 1}
    assert logic.testers_by(sign_ins, "role").to_dict() == {"EMA officer": 1, "Other": 1}


# --- Supabase requests (faked) ---------------------------------------------------------------------


class FakeResponse:
    def __init__(self, data=None):
        self.data = data or []

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


def test_insert_uses_public_key_and_does_not_read_back(monkeypatch):
    calls = {}
    monkeypatch.setattr(app_storage.requests, "post",
                        lambda url, **kw: calls.update(url=url, **kw) or FakeResponse())
    store = app_storage.SupabaseStorage("https://x.supabase.co/", "sb_publishable_abc", "sb_secret_xyz")
    store.insert("feedback", {"rating": 5})
    assert calls["url"] == "https://x.supabase.co/rest/v1/feedback"
    assert calls["headers"]["apikey"] == "sb_publishable_abc"
    assert "sb_secret" not in str(calls["headers"])
    assert calls["headers"]["Prefer"] == "return=minimal"


def test_fetch_uses_secret_key_and_pages(monkeypatch):
    pages = [[{"created_at": "t"}] * app_storage.PAGE_SIZE, [{"created_at": "t"}] * 3]
    seen = []

    def fake_get(url, **kw):
        seen.append(kw)
        return FakeResponse(pages[len(seen) - 1])

    monkeypatch.setattr(app_storage.requests, "get", fake_get)
    store = app_storage.SupabaseStorage("https://x.supabase.co", "pub", "eyJsecret")
    assert len(store.fetch("visits")) == app_storage.PAGE_SIZE + 3
    assert seen[0]["headers"]["apikey"] == "eyJsecret" and seen[0]["headers"]["Authorization"] == "Bearer eyJsecret"
    assert seen[1]["params"]["offset"] == app_storage.PAGE_SIZE


def test_fetch_without_secret_key_refuses():
    with pytest.raises(PermissionError):
        app_storage.SupabaseStorage("https://x.supabase.co", "pub").fetch("visits")


def test_storage_choice_from_secrets():
    assert app_storage.get_storage({}) is app_storage.MEMORY
    chosen = app_storage.get_storage({"supabase": {"url": "https://x.supabase.co", "public_key": "p"}})
    assert isinstance(chosen, app_storage.SupabaseStorage) and not chosen.can_read


# --- database SQL ----------------------------------------------------------------------------------


def sql_columns(table: str) -> set[str]:
    body = re.search(rf"create table public\.{table} \((.*?)\n\);", SQL, re.S).group(1)
    return {line.split()[0] for line in body.strip().splitlines() if line.strip() and not line.strip().startswith("--")}


def test_sql_turns_on_row_level_security_and_never_lets_public_read():
    for table in app_storage.TABLES:
        assert f"alter table public.{table} enable row level security" in SQL.replace("   ", " ").replace("  ", " ")
    assert "for select" not in SQL.lower()
    assert "grant insert on public.sign_ins, public.visits, public.feedback to anon" in SQL
    assert re.search(r"revoke all on .* from anon, authenticated", SQL)


def test_sql_allowed_values_match_the_app():
    for value in logic.ROLES + logic.UNDERSTOOD + logic.WOULD_CHANGE:
        assert f"'{value}'" in SQL


# --- secrets stay out of GitHub ---------------------------------------------------------------------


def test_secrets_files_are_git_ignored_and_untracked():
    for path in [".streamlit/secrets.toml", "app/.streamlit/secrets.toml", ".env"]:
        assert subprocess.run(["git", "check-ignore", "-q", path], cwd=PROJECT).returncode == 0, path
    tracked = subprocess.run(["git", "ls-files"], cwd=PROJECT, capture_output=True, text=True).stdout.split()
    assert not [f for f in tracked if f.endswith("secrets.toml") or f.endswith(".env")]


def test_app_code_contains_no_keys_or_passwords():
    for path in APP.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"(sb_secret_|sb_publishable_|eyJhbGci)[A-Za-z0-9_\-]{10,}", text), path
        assert not re.search(r"password\s*=\s*[\"'][^\"']+[\"']", text), path


# --- the real pages, driven like a user would ---------------------------------------------------------


PAGES = ["page_overview.py", "page_map.py", "page_alerts.py", "page_weather.py", "page_fires.py",
         "page_reports.py", "page_guidance.py", "page_resources.py", "page_settings.py",
         "page_feedback.py", "page_more.py"]


# Tests must never use the real .streamlit/secrets.toml (real database, real password).
# AppTest only ignores that file when a test gives it its own secrets, so every test does.
TEST_SECRETS = {"test_only": {"note": "no database, no dashboard password"}}


def app(file: str) -> AppTest:
    at = AppTest.from_file(str(APP / file), default_timeout=60)
    at.secrets.update(TEST_SECRETS)
    return at


def public_app() -> AppTest:
    return app("streamlit_app.py").run()


def button(at: AppTest, label: str):
    return [b for b in at.button if b.label == label][0]


def sign_in(at: AppTest, consent: bool = True, start: str = "nav_sign_in") -> AppTest:
    """Continue as a guest (name, role, district)."""
    at.button(key=start).click().run()  # homepage -> sign-in form
    at.button(key="go_guest").click().run()
    at.text_input[0].set_value("Tendai Moyo")
    at.selectbox[0].set_value("Small-scale farmer")
    at.selectbox[1].set_value("Makoni")
    at.checkbox[0].set_value(consent)
    button(at, "Continue as guest").click()
    return at.run()


EMAIL, PASSWORD = "tendai@example.com", "veld-fire-2026"


def create_account(at: AppTest, email: str = EMAIL, password: str = PASSWORD, again: str | None = None,
                   consent: bool = True) -> AppTest:
    at.button(key="cta_start").click().run()  # "Get started" opens Create account
    for box, value in zip(at.text_input, ["Tendai Moyo", email, password, password if again is None else again]):
        box.set_value(value)
    at.selectbox[0].set_value("AGRITEX extension officer")
    at.selectbox[1].set_value("Makoni")
    at.checkbox[0].set_value(consent)
    button(at, "Create account").click()
    return at.run()


def account_sign_in(at: AppTest, email: str = EMAIL, password: str = PASSWORD) -> AppTest:
    at.text_input(key="signin_email").set_value(email)
    at.text_input[1].set_value(password)
    button(at, "Sign in").click()
    return at.run()


def test_sign_in_page_starts_on_email_and_password():
    at = public_app()
    at.button(key="nav_sign_in").click().run()
    assert at.session_state["auth_mode"] == "signin"
    assert [b.label for b in at.text_input] == ["Email", "Password"]
    assert at.button(key="go_create") and at.button(key="go_guest")
    proto = at.text_input[1].proto
    assert proto.type == proto.PASSWORD  # dots, not letters


def test_get_started_opens_create_account_and_log_in_link_switches_back():
    at = public_app()
    at.button(key="cta_start").click().run()
    assert any("Create your account" in m.value for m in at.markdown)
    assert at.text_input[0].label == "Your name"
    at.button(key="go_signin").click().run()  # "Have an account? Log in"
    assert any("Welcome back" in m.value for m in at.markdown)
    assert [b.label for b in at.text_input] == ["Email", "Password"]
    at.button(key="go_guest").click().run()
    assert any("Continue as a guest" in m.value for m in at.markdown)
    at.button(key="go_email").click().run()
    assert at.session_state["auth_mode"] == "signin"


def test_sign_in_page_fonts_are_stored_in_the_app():
    import app_ui as ui
    fonts = APP / "static" / "fonts"
    for name in ["inter-latin.woff2", "inter-tight-latin.woff2"]:
        data = (fonts / name).read_bytes()
        assert data[:4] == b"wOF2" and len(data) < 100_000, name
        assert f"{ui.FONTS}/{name}" in ui.CSS
    assert "SIL Open Font License" in (fonts / "OFL.txt").read_text(encoding="utf-8")
    assert "fonts.googleapis" not in ui.CSS  # no request to Google for every visitor


def test_create_account_then_sign_in_with_email_and_password():
    at = create_account(public_app())
    assert not at.exception
    assert any("account is ready" in s.value for s in at.success)
    assert at.session_state["auth_mode"] == "signin"
    assert at.text_input(key="signin_email").value == EMAIL  # filled in for them
    assert app_storage.MEMORY.rows["sign_ins"] == []  # not signed in until they sign in

    at = account_sign_in(at)
    assert not at.exception and at.session_state["tester"]["district"] == "Makoni"
    row = app_storage.MEMORY.rows["sign_ins"][0]
    assert row["role"] == "AGRITEX extension officer" and len(row["tester_key"]) == 16
    assert EMAIL not in str(row) and PASSWORD not in str(row)  # no email or password in our tables
    at.switch_page("page_settings.py").run()
    assert any(EMAIL in c.value for c in at.caption)


def test_existing_email_is_told_it_already_has_an_account():
    at = create_account(public_app())
    at.button(key="back_home").click().run()
    at = create_account(at, password="another-password")
    assert any("already have an account" in i.value for i in at.info)
    assert at.session_state["auth_mode"] == "signin"
    assert at.text_input(key="signin_email").value == EMAIL
    assert len(app_storage.MEMORY_AUTH.users) == 1


def test_returning_user_signs_back_in_after_signing_out():
    at = account_sign_in(create_account(public_app()))
    first_key = at.session_state["tester"]["key"]
    at.switch_page("page_settings.py").run()
    at.button(key="settings_sign_out").click().run()
    assert "tester" not in at.session_state
    at.button(key="nav_sign_in").click().run()
    at = account_sign_in(at)
    assert at.session_state["tester"]["key"] == first_key  # same person, same code


def test_wrong_password_is_refused_and_many_tries_are_blocked():
    at = create_account(public_app())
    for _ in range(5):
        at = account_sign_in(at, password="wrong-password")
        assert any("Wrong email or password" in w.value for w in at.warning)
    at = account_sign_in(at)  # even the right password must wait now
    assert any("wait 5 minutes" in w.value for w in at.warning) and "tester" not in at.session_state


def test_create_account_checks_the_form():
    errors = logic.account_errors("", None, None, "not-an-email", "short", "short", False)
    assert len(errors) == 6
    assert logic.account_errors("Tendai", "Other", "Makoni", "t@example.com", "long-enough", "different", True) \
        == ["The two passwords are not the same."]
    assert logic.account_errors("Tendai", "Other", "Makoni", "t@example.com", "long-enough", "long-enough", True) == []
    at = create_account(public_app(), again="something-else")
    assert any("not the same" in w.value for w in at.warning) and not app_storage.MEMORY_AUTH.users


def test_supabase_answers_are_read_correctly():
    read_up, read_in = app_storage.sign_up_result, app_storage.sign_in_result
    assert read_up(200, {"id": "u1", "email": "a@b.co", "identities": []}).status == "already_exists"
    assert read_up(200, {"id": "u1", "email": "a@b.co", "identities": [{"id": "x"}]}).status == "check_email"
    assert read_up(200, {"access_token": "t", "user": {"id": "u1", "identities": [{}]}}).status == "signed_in"
    assert read_up(422, {"error_code": "user_already_exists"}).status == "already_exists"
    assert read_up(422, {"error_code": "weak_password"}).status == "weak_password"
    assert read_up(429, {"error_code": "over_email_send_rate_limit"}).status == "rate_limited"
    assert read_up(599, {}).status == "error"
    ok = read_in(200, {"access_token": "t", "user": {"id": "u1", "email": "a@b.co",
                                                     "user_metadata": {"district": "Makoni"}}})
    assert (ok.status, ok.user_id, ok.profile["district"]) == ("signed_in", "u1", "Makoni")
    assert read_in(400, {"error_code": "invalid_credentials"}).status == "wrong_password"
    assert read_in(400, {"error_code": "email_not_confirmed"}).status == "not_confirmed"
    assert read_in(400, {"error": "invalid_grant", "error_description": "Email not confirmed"}).status \
        == "not_confirmed"
    assert read_in(599, {}).status == "error"


def test_test_accounts_never_keep_the_password_itself():
    app_storage.MEMORY_AUTH.sign_up(EMAIL, PASSWORD, {"name": "Tendai"})
    assert PASSWORD not in str(app_storage.MEMORY_AUTH.users)
    assert app_storage.MEMORY_AUTH.sign_in(EMAIL.upper(), PASSWORD).status == "signed_in"


def test_supabase_secrets_use_supabase_auth_with_the_public_key_only():
    auth = app_storage.get_auth({"supabase": {"url": "https://x.supabase.co", "public_key": "pub",
                                              "secret_key": "sec"}})
    assert isinstance(auth, app_storage.SupabaseAuth) and auth.public_key == "pub"
    assert "sec" not in str(vars(auth))
    assert app_storage.get_auth({}) is app_storage.MEMORY_AUTH


def test_notice_is_first_on_the_page():
    at = public_app()
    assert not at.exception
    assert at.error[0].value.strip("* ") == logic.NOTICE


def test_homepage_shows_this_weeks_real_numbers_but_nothing_personal():
    at = public_app()
    assert not at.exception
    page = " ".join(m.value for m in at.markdown)
    assert "Know the risk.<br>Protect your land." in page
    counts = logic.district_counts(logic.load_forecast("latest"))
    for level, label in [("high", "High risk districts"), ("medium", "Medium risk districts")]:
        assert f"<div class='label'>{label}</div><div class='num'>{counts[level]:,}</div>" in page
    assert "Forecasts are experimental" in page and at.error[0].value.strip("* ") == logic.NOTICE
    assert at.get("deck_gl_json_chart")  # the real map preview
    assert not at.text_input and not at.radio  # no sign-in or feedback form until asked
    assert app_storage.MEMORY.rows["sign_ins"] == []


def test_sign_in_form_opens_from_the_homepage_and_back():
    at = public_app()
    at.button(key="nav_sign_in").click().run()
    assert at.text_input[0].label == "Email"
    at.button(key="back_home").click().run()
    assert not at.text_input and at.button(key="nav_sign_in")


def test_feedback_is_easy_to_find():
    at = sign_in(public_app(), start="footer_feedback")  # homepage footer -> sign in -> feedback form
    assert not at.exception
    assert any(m.value == "## Feedback" for m in at.markdown) and at.radio
    at = sign_in(public_app())  # the Overview page links to it too
    assert any(link.proto.page == "page_feedback" and link.proto.label == "Give feedback"
               for link in at.get("page_link"))


def test_explore_risk_map_goes_to_the_map_after_sign_in():
    at = sign_in(public_app(), start="hero_map")
    assert not at.exception
    assert any(m.value == "## Fire Risk Map" for m in at.markdown)


def test_english_and_shona_alert_card():
    at = sign_in(public_app())
    shona = logic.load_alert("sn")["card_title"]
    assert any(shona in m.value for m in at.markdown)
    at.session_state["language"] = "en"
    at.run()
    english = logic.load_alert("en")["card_title"]
    assert any(english in m.value for m in at.markdown) and not any(shona in m.value for m in at.markdown)


def test_sign_in_without_consent_is_refused():
    at = sign_in(public_app(), consent=False)
    assert any("consent" in w.value for w in at.warning)
    assert app_storage.MEMORY.rows["sign_ins"] == []


def test_every_page_works_and_starts_with_the_notice():
    at = sign_in(public_app())
    for week in ["latest", "example"]:
        at.session_state["week_choice"] = week
        for page in PAGES:
            at.switch_page(page).run()
            assert not at.exception, (week, page)
            assert at.error[0].value.strip("* ") == logic.NOTICE, page
            example_label = any("Example from fire season" in w.value for w in at.warning)
            assert example_label == (week == "example"), (week, page)


def test_dashboard_shows_words_next_to_colours_and_district_search():
    at = sign_in(public_app())
    html_parts = " ".join(m.value for m in at.markdown)
    for level in logic.RISK_ORDER:  # legend: each colour followed by its words
        assert f"background:{logic.RISK_HEX[level]}'></i>{logic.RISK_WORDS[level]}" in html_parts, level
    at.selectbox(key="district_search").set_value("Chimanimani").run()
    assert not at.exception
    level = logic.district_level(logic.load_forecast("latest"), "Chimanimani")
    assert any("Chimanimani" in m.value and logic.RISK_WORDS[level] in m.value for m in at.markdown)


def test_full_tester_journey_saves_only_known_columns():
    at = sign_in(public_app())
    assert not at.exception
    saved = app_storage.MEMORY.rows["sign_ins"][0]
    assert saved["name"] == "Tendai Moyo" and saved["consent"] is True and len(saved["tester_key"]) == 16
    assert len(app_storage.MEMORY.rows["visits"]) == 1

    # look at the fire-season example, then give feedback
    at.session_state["week_choice"] = "example"
    at.switch_page("page_feedback.py").run()
    at.radio[0].set_value("Yes")
    at.radio[1].set_value("Maybe")
    at.text_area[0].set_value("The colours")
    at.radio[2].set_value(4)
    [b for b in at.button if b.label == "Send feedback"][0].click()
    at.run()
    assert not at.exception
    feedback = app_storage.MEMORY.rows["feedback"][0]
    assert feedback["rating"] == 4 and feedback["week_shown"].startswith("2026-09") and "name" not in feedback
    assert any("Thank you" in s.value for s in at.success)
    assert len(app_storage.MEMORY.rows["visits"]) == 1  # still one visit per session

    # every saved row fits the Supabase tables exactly (apart from id/created_at, filled by the database)
    for table in app_storage.TABLES:
        for row in app_storage.MEMORY.rows[table]:
            assert set(row) - {"id", "created_at"} <= sql_columns(table), table


def test_sign_out_returns_to_sign_in():
    at = sign_in(public_app())
    at.switch_page("page_more.py").run()
    [b for b in at.button if b.label == "Sign out"][0].click()
    at.run()
    assert "tester" not in at.session_state
    assert at.button(key="nav_sign_in")  # back on the homepage


def test_more_page_has_team_login_link_to_the_locked_dashboard():
    at = sign_in(public_app())
    at.switch_page("page_more.py").run()
    links = [link for link in at.get("page_link") if link.proto.label == "Team login"]
    assert len(links) == 1 and links[0].proto.page.endswith("dashboard")

    at.switch_page("page_dashboard.py").run()  # following the link: still asks for the password
    assert not at.exception and not at.metric


def test_dashboard_needs_the_right_password():
    at = app("page_dashboard.py")
    at.secrets["dashboard"] = {"password": "correct horse"}
    at.run()
    assert not at.metric  # nothing shown before the password
    at.text_input[0].set_value("wrong")
    at.button[0].click()
    at.run()
    assert any("Wrong password" in e.value for e in at.error) and not at.metric

    at.text_input[0].set_value("correct horse")
    at.button[0].click()
    at.run()
    assert not at.exception
    assert [m.label for m in at.metric] == ["Total sign-ins", "Unique testers", "Understood the alert", "Average rating"]


def test_dashboard_without_password_configured_stays_closed():
    at = app("page_dashboard.py").run()
    assert any("No dashboard password" in e.value for e in at.error)
    assert not at.text_input
