"""The public homepage (before sign-in): what AlertMe does, this week's real risk overview and map,
how it works, guidance, who it is for, and the footer with the disclaimer.

Every number here comes from app/data/ (this week's forecast), never from the design pictures.
"""

import html

import streamlit as st

import app_logic as logic
import app_ui as ui

CONTACT = "[CONTACT DETAILS]"  # Petra: put the team's contact details here (also used on the sign-in page)

STEPS = [
    ("satellite", "Monitor", "NASA satellites record fires across Zimbabwe every day."),
    ("flame", "Predict", "Every Monday a model uses recent fires, past fire seasons and weather to estimate "
                         "each 11 km square's chance of fire that week."),
    ("bell", "Alert", "Districts are marked High, Medium or Low, with alerts in Shona and English."),
    ("leaf", "Act", "Farmers, AGRITEX and EMA officers plan fire prevention before fires start."),
]
USERS = [
    ("Farmers", "See your district's risk each week and plan land clearing safely."),
    ("AGRITEX officers", "Know which districts to visit first with fire-prevention advice."),
    ("EMA and environmental groups", "Spot high-risk areas early and plan awareness campaigns."),
    ("Communities", "Agree on fireguards and safe burning before the dry season peaks."),
]


def go_sign_in(after: str | None = None) -> None:
    st.session_state.signing_in = True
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

    # --- hero: message and buttons, with this week's real map beside it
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
                ui.card_title("This week's risk", week_text)
                ui.risk_map(forecast, key="home_map", height=330)
                ui.legend()

    # --- this week's overview (real numbers)
    st.markdown(f"### This week's risk overview <span class='am-muted'>{week_text}</span>", unsafe_allow_html=True)
    ui.stat_cards(forecast, week)
    national = logic.national_weather(weather)
    with ui.card("homeweather"):
        ui.card_title("Last week's weather across Zimbabwe", "national average, NASA POWER")
        st.markdown(
            "<div class='am-weather am-weather-4'>"
            f"<div><b>{ui.icon('sun', 22, ui.BUTTON)}{national['hottest_c']:.0f}°C</b><small>Hottest day</small></div>"
            f"<div><b>{ui.icon('drop', 22, ui.GREEN_2)}{national['humidity_pct']:.0f}%</b><small>Humidity</small></div>"
            f"<div><b>{ui.icon('wind', 22, ui.GREEN_2)}{national['wind_max_kmh']:.0f} km/h</b>"
            "<small>Strongest wind</small></div>"
            f"<div><b>{ui.icon('rain', 22, ui.GREEN_2)}{national['rain_mm']:.0f} mm</b><small>Rain (week)</small></div>"
            "</div>", unsafe_allow_html=True)
        st.caption(f"Measured {logic.nice_week(week['weather_start'], week['weather_end'])}. Not a weather forecast.")

    # --- how it works
    anchor("how-it-works")
    st.markdown("### How AlertMe works")
    st.markdown("<div class='am-steps'>" + "".join(
        f"<div class='am-step'><div class='am-step-icon'>{ui.icon(name, 26, ui.FOREST)}</div>"
        f"<span class='am-tag'>Step {n}</span><h4>{title}</h4><p>{html.escape(text)}</p></div>"
        for n, (name, title, text) in enumerate(STEPS, 1)) + "</div>", unsafe_allow_html=True)

    # --- guidance and why it matters
    anchor("guidance")
    left, right = st.columns(2, gap="medium")
    with left, ui.card("homeguidance"):
        ui.card_title("Farmer guidance")
        tips, _ = logic.guidance_tips("en")
        ui.tips(tips[:4])
        shona = logic.load_alert("sn")
        st.markdown(f"<div class='am-shona'><span class='am-tag'>Shona</span> "
                    f"<b>{html.escape(shona.get('card_title', ''))}</b> {html.escape(shona.get('card_text', ''))}"
                    "</div>", unsafe_allow_html=True)
    with right, ui.card("impact"):
        example = info["example"]
        example_fires = logic.fires_last_week(logic.load_forecast("example"))["fires"]
        tested = info["tested_2024_2025"]
        ui.card_title("Why early warnings matter")
        st.markdown(
            "Veld fires burn crops, grazing land, homes and wildlife. Many start when land is cleared by burning "
            "in hot, dry and windy weather. A warning a few days ahead gives time to make fireguards, delay "
            "burning and warn neighbours.")
        st.markdown(
            f"<div class='am-facts'><div><b>{example_fires:,}</b><small>fires seen by satellite in one week of the "
            f"2026 fire season ({logic.nice_week(example['fires_start'], example['fires_end'])})</small></div>"
            f"<div><b>{tested['fires_caught_%']:.0f}%</b><small>of the 11 km squares that burned had been marked High risk "
            "in a test on 2024–2025</small></div></div>", unsafe_allow_html=True)

    # --- who uses it
    st.markdown("### Who AlertMe is for")
    st.markdown("<div class='am-users'>" + "".join(
        f"<div class='am-user-card'><h4>{html.escape(title)}</h4><p>{html.escape(text)}</p></div>"
        for title, text in USERS) + "</div>", unsafe_allow_html=True)

    with st.container(key="cta"):
        a, b = st.columns([3, 1], vertical_alignment="center")
        a.markdown("<h3>See your district's fire risk this week</h3>"
                   "<p>Sign in with your name, role and district to see your alert and give feedback.</p>",
                   unsafe_allow_html=True)
        b.button("Get started", key="cta_start", type="primary", on_click=go_sign_in, width="stretch")

    footer(info)


def footer(info: dict) -> None:
    anchor("about")
    with st.container(key="footer"):
        about, data, privacy = st.columns(3, gap="large")
        about.markdown(f"{ui.LOGO_HTML}<p>A student project testing weekly veld-fire warnings for Zimbabwe.</p>"
                       f"<p>Contact: {html.escape(CONTACT)}</p>", unsafe_allow_html=True)
        data.markdown(
            "<b>Data</b><br>Fires: NASA FIRMS (VIIRS)<br>Weather: NASA POWER<br>"
            "Districts: geoBoundaries (CC BY 3.0 IGO)<br>"
            f"Forecast updated {logic.nice_date(info['generated'])}", unsafe_allow_html=True)
        privacy.markdown(
            "<b>Privacy</b><br>We store your name, role and district only if you sign in and agree, plus the pages "
            "you open and your feedback. Names never appear in reports or downloads.", unsafe_allow_html=True)
        st.markdown(
            "<p class='am-disclaimer'>Forecasts are experimental. They show chances, not certainties, and must "
            "not be the only reason for deciding when to burn. Low risk: still follow the fire rules.</p>",
            unsafe_allow_html=True)
