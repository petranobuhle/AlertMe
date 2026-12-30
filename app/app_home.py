"""The public homepage (before sign-in), laid out like the AlertMe design:
photo hero with this week's real map, the weekly risk overview, why early warnings matter with
last week's weather, how it works, guidance, who it is for, and the footer with the disclaimer.

Every number comes from app/data/ (this week's forecast), never from the design pictures.
The pictures are AI-generated illustrations (see app_ui.PICTURES), and the footer says so.
"""

import html

import streamlit as st

import app_logic as logic
import app_ui as ui


STEPS = [
    ("satellite", "Monitor", "NASA satellites detect fires and hotspots every day."),
    ("flame", "Predict", "A model reads recent fires, past fire seasons and weather."),
    ("bell", "Alert", "Clear weekly warnings in Shona and English."),
    ("leaf", "Act", "Take action and protect your community."),
]
USERS = [  # (picture, title, text)
    ("fireguard", "Farmers", "See your district's risk each week and plan land clearing safely."),
    ("extension-officer", "AGRITEX officers", "Know which districts to visit first with fire-prevention advice."),
    ("veld-fire", "EMA and environmental groups", "Spot high-risk areas early and plan awareness campaigns."),
    ("homestead", "Communities", "Agree on fireguards and safe burning before the dry season peaks."),
]


def go_sign_in(after: str | None = None, mode: str = "signin") -> None:
    st.session_state.signing_in = True
    st.session_state.auth_mode = mode  # "create" for Get started
    st.session_state.scroll_top = True  # open the sign-in page at its top
    if after:
        st.session_state.after_sign_in = after


def top_nav(home: bool = True) -> None:
    with st.container(key="topnav"):
        left, middle, right = st.columns([2, 4, 1.3], vertical_alignment="center")
        left.markdown(ui.LOGO_HTML, unsafe_allow_html=True)
        if home:
            middle.markdown(
                "<div class='am-navlinks'><a href='#how-it-works'>How it works</a><a href='#risk-map'>Risk map</a>"
                "<a href='#guidance'>Guidance</a><a href='#about'>About</a></div>", unsafe_allow_html=True)
            right.button("Sign in", key="nav_sign_in", on_click=go_sign_in, width="stretch")


def anchor(name: str) -> None:
    st.markdown(f"<div id='{name}' class='am-anchor'></div>", unsafe_allow_html=True)


def landing() -> None:
    info = logic.load_info()
    week = info["latest"]
    forecast = ui.load_or_stop(logic.load_forecast, "latest")
    weather = ui.load_or_stop(logic.load_weather, "latest")
    week_text = logic.nice_week(week["week_start"], week["week_end"])

    top_nav()

    # --- hero: photo, message and buttons, this week's real map, then the weekly overview strip
    with st.container(key="hero"):
        text, preview = st.columns([5, 4], gap="large", vertical_alignment="center")
        with text:
            st.markdown("<h1>Know the risk.<br>Protect your land.</h1>"
                        "<p class='am-lead'>Weekly veld-fire risk forecasts for Zimbabwe, made from NASA satellite "
                        "fire data and weather data, with simple warnings in Shona and English.</p>",
                        unsafe_allow_html=True)
            a, b = st.columns(2)
            a.button("Explore Risk Map", key="hero_map", type="primary", on_click=go_sign_in,
                     args=("page_map.py",), width="stretch")
            b.markdown("<a class='am-ghost' href='#how-it-works'>Learn How It Works</a>", unsafe_allow_html=True)
        with preview:
            anchor("risk-map")
            with ui.card("homemap"):
                ui.card_title("This week's fire risk", week_text)
                ui.risk_map(forecast, key="home_map", height=320)
                ui.legend()
        with st.container(key="overview"):
            st.markdown(f"<div class='am-overview-title'><b>This Week's Risk Overview</b>"
                        f"<span>{html.escape(week_text)}</span></div>", unsafe_allow_html=True)
            ui.stat_cards(forecast, week)

    # --- why early warnings matter (with the 4 steps), and last week's weather
    anchor("how-it-works")
    left, right = st.columns([3, 2], gap="medium")
    with left, ui.card("why"):
        ui.card_title("Why Early Warnings Save Lives and Livelihoods")
        st.markdown(
            "<p class='am-muted' style='font-size:.95rem'>Veld fires destroy crops, grazing land, homes and wildlife. "
            "Many start when land is cleared by burning in hot, dry and windy weather. A warning a few days ahead "
            "gives time to make fireguards, delay burning and warn neighbours.</p>"
            "<div class='am-steps'>" + "".join(
                f"<div class='am-step'><div class='am-step-icon'>{ui.icon(name, 26, ui.BUTTON)}</div>"
                f"<h4>{title}</h4><p>{html.escape(text)}</p></div>" for name, title, text in STEPS) + "</div>",
            unsafe_allow_html=True)
    with right, ui.card("homeweather"):
        national = logic.national_weather(weather)
        ui.card_title("Last week's weather", "Zimbabwe average")
        st.markdown(
            "<div class='am-weather am-weather-4 am-weather-col'>"
            f"<div><b>{ui.icon('sun', 26, ui.BUTTON)}</b><b>{national['hottest_c']:.0f}°C</b><small>Hottest day</small></div>"
            f"<div><b>{ui.icon('drop', 26, ui.GREEN_2)}</b><b>{national['humidity_pct']:.0f}%</b><small>Humidity</small></div>"
            f"<div><b>{ui.icon('wind', 26, ui.GREEN_2)}</b><b>{national['wind_max_kmh']:.0f} km/h</b>"
            "<small>Wind</small></div>"
            f"<div><b>{ui.icon('rain', 26, ui.GREEN_2)}</b><b>{national['rain_mm']:.0f} mm</b><small>Rain (week)</small></div>"
            "</div>", unsafe_allow_html=True)
        st.caption(f"Measured by NASA POWER, {logic.nice_week(week['weather_start'], week['weather_end'])}. "
                   "Not a weather forecast.")

    # --- the fire picture with two real facts
    left, right = st.columns([1, 1], gap="medium", vertical_alignment="center")
    with left:
        st.markdown(ui.picture("veld-fire", "am-photo"), unsafe_allow_html=True)
    with right, ui.card("impact"):
        example = info["example"]
        example_fires = logic.fires_last_week(logic.load_forecast("example"))["fires"]
        tested = info["tested_2024_2025"]
        ui.card_title("What the data shows")
        st.markdown(
            f"<div class='am-facts'><div><b>{example_fires:,}</b><small>fires seen by satellite in one week of the "
            f"2026 fire season ({logic.nice_week(example['fires_start'], example['fires_end'])})</small></div>"
            f"<div><b>{tested['fires_caught_%']:.0f}%</b><small>of the 11 km squares that burned had been marked "
            "High risk in a test on 2024–2025</small></div></div>", unsafe_allow_html=True)
        st.caption("Satellite fires from NASA FIRMS. The test used years the model never saw.")

    # --- guidance
    anchor("guidance")
    left, right = st.columns([2, 3], gap="medium", vertical_alignment="center")
    with left:
        st.markdown(ui.picture("no-burn", "am-photo"), unsafe_allow_html=True)
    with right, ui.card("homeguidance"):
        ui.card_title("Farmer Guidance")
        tips, _ = logic.guidance_tips("en")
        ui.tips(tips[:4])
        shona = logic.load_alert("sn")
        st.markdown(f"<div class='am-shona'><span class='am-tag'>Shona</span> "
                    f"<b>{html.escape(shona.get('card_title', ''))}</b> {html.escape(shona.get('card_text', ''))}"
                    "</div>", unsafe_allow_html=True)

    # --- who uses it
    st.markdown("### Who AlertMe is for")
    st.markdown("<div class='am-users'>" + "".join(
        f"<div class='am-user-card'>{ui.picture(name, 'am-user-photo')}<div class='am-user-text'>"
        f"<h4>{html.escape(title)}</h4><p>{html.escape(text)}</p></div></div>"
        for name, title, text in USERS) + "</div>", unsafe_allow_html=True)

    with st.container(key="cta"):
        a, b = st.columns([3, 1], vertical_alignment="center")
        a.markdown("<h3>See your district's fire risk this week</h3>"
                   "<p>Sign in with your name, role and district to see your alert and give feedback.</p>",
                   unsafe_allow_html=True)
        b.button("Get started", key="cta_start", type="primary", on_click=go_sign_in,
                 args=(None, "create"), width="stretch")

    footer(info)


def footer(info: dict) -> None:
    anchor("about")
    with st.container(key="footer"):
        about, data, privacy = st.columns(3, gap="large")
        about.markdown(f"{ui.LOGO_HTML}<p>A student project testing weekly veld-fire warnings for Zimbabwe.</p>"
                       f"<p>Contact: {ui.CONTACT_LINK}</p>", unsafe_allow_html=True)
        about.button("Give feedback", key="footer_feedback", on_click=go_sign_in, args=("page_feedback.py",))
        data.markdown(
            "<b>Data</b><br>Fires: NASA FIRMS (VIIRS)<br>Weather: NASA POWER<br>"
            "Districts: geoBoundaries (CC BY 3.0 IGO)<br>"
            f"Forecast updated {logic.nice_date(info['generated'])}", unsafe_allow_html=True)
        privacy.markdown(
            "<b>Privacy</b><br>We store your name, role and district only if you sign in and agree, plus the pages "
            "you open and your feedback. If you create an account, your email and a scrambled form of your "
            "password are kept by our sign-in service. Names never appear in reports or downloads.", unsafe_allow_html=True)
        st.markdown(
            "<p class='am-disclaimer'>Forecasts are experimental. They show chances, not certainties, and must "
            "not be the only reason for deciding when to burn. Low risk: still follow the fire rules.<br>"
            f"{ui.COPYRIGHT}</p>", unsafe_allow_html=True)
