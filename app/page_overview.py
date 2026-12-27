"""Overview (Home): green banner, number cards, district map, Shona alert, weather and satellite fires."""

import html

import streamlit as st

import app_logic as logic
import app_ui as ui
from app_common import tester

me = tester()
info = logic.load_info()
which = ui.week_choice()
week = info[which]
forecast = logic.load_forecast(which)
level = logic.district_level(forecast, me["district"])
alert = logic.load_alert()
alert_count = len(logic.alerts_this_week(forecast))
week_text = logic.nice_week(week["week_start"], week["week_end"])

ui.phone_bar()
ui.banner(me, forecast, alert, alert_count)
ui.week_row(info)
ui.stat_cards(forecast, week)

left, right = st.columns([3, 2], gap="medium")

with left, ui.card("map"):
    head, link = st.columns([3, 1], vertical_alignment="center")
    with head:
        ui.card_title("Veld Fire Risk Map")
        st.caption(f"7-day forecast ({week_text})")
    link.page_link("page_map.py", label="View full map", icon=":material/open_in_full:")
    ui.district_map(forecast, height=420)
    ui.legend()

with right:
    with st.container(key="alertcard"):  # red Shona alert card (text from app/content/alert_sn.toml)
        st.markdown(f"<h3>{ui.icon('warning', 24)} "
                    f"{html.escape(logic.fill_text(alert, 'card_title', me['district'], level))}</h3>",
                    unsafe_allow_html=True)
        st.markdown(logic.fill_text(alert, "card_text", me["district"], level))
        st.markdown(f"**{me['district']}** ({week_text}): {ui.pill(level)} "
                    f"{html.escape(logic.RISK_WORDS[level])}", unsafe_allow_html=True)
        st.page_link("page_map.py", label=logic.fill_text(alert, "button", me["district"], level),
                     icon=":material/map:")
    ui.phone_tiles()

    with ui.card("weather"):
        weather = logic.load_weather(which)
        national = logic.national_weather(weather)
        ui.card_title("Weather & Fire Conditions", "national average, last week")
        st.markdown(  # one row, also on phones
            "<div class='am-weather'>"
            f"<div><b>{ui.icon('sun', 22, ui.BUTTON)}{national['hottest_c']:.0f}°C</b><small>Hottest day</small></div>"
            f"<div><b>{ui.icon('wind', 22, ui.GREEN_2)}{national['wind_max_kmh']:.0f} km/h</b><small>Wind</small></div>"
            f"<div><b>{ui.icon('drop', 22, ui.GREEN_2)}{national['humidity_pct']:.0f}%</b>"
            "<small>Humidity</small></div></div>",
            unsafe_allow_html=True)
        mine = weather[weather["district"] == me["district"]]
        if not mine.empty:
            w = mine.iloc[0]
            st.markdown(f"<span class='am-muted'>{html.escape(me['district'])}: hottest {w['hottest_c']:.0f}°C, "
                        f"wind {w['wind_max_kmh']:.0f} km/h, humidity {w['humidity_pct']:.0f}%, "
                        f"rain {w['rain_mm']:.0f} mm</span>", unsafe_allow_html=True)
        st.caption(f"NASA POWER, {logic.nice_week(week['weather_start'], week['weather_end'])}")

    with ui.card("fires"):
        fires = logic.fires_last_week(forecast)
        previous = (week.get("previous_week") or {}).get("fires")
        ui.card_title("Recent Satellite Fires", "last week")
        st.markdown(f"<span class='am-big'>{fires['fires']:,}</span> fires detected in "
                    f"**{fires['squares']:,}** squares of about 11 km", unsafe_allow_html=True)
        change = logic.change_text(fires["fires"], previous)
        if change:
            st.caption(change)
        st.caption(f"NASA FIRMS, {logic.nice_week(week['fires_start'], week['fires_end'])}")
        st.page_link("page_fires.py", label="Fires by district", icon=":material/arrow_forward:")
