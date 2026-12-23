"""Overview (Kumba): alert card, legend, district map, alerts, weather and satellite fires."""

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

ui.header("Overview", f"Veld fire risk forecast for {logic.nice_week(week['week_start'], week['week_end'])}", info)

left, right = st.columns([1, 2], gap="medium")

with left:
    with st.container(key="alertcard"):
        st.markdown(f"### ⚠️ {html.escape(logic.fill_text(alert, 'card_title', me['district'], level))}")
        st.markdown(logic.fill_text(alert, "card_text", me["district"], level))
        st.markdown(f"**{me['district']}: {logic.RISK_LABELS.get(level, 'unknown')} risk**  \n"
                    f"{logic.nice_week(week['week_start'], week['week_end'])}")
        st.page_link("page_map.py", label=logic.fill_text(alert, "button", me["district"], level),
                     icon=":material/arrow_forward:")

    with ui.card("legend"):
        ui.card_title("Fire risk (7-day forecast)")
        st.markdown(
            "<div class='am-legend' style='display:flex;flex-direction:column'>" + "".join(
                f"<span><i style='background:{logic.RISK_HEX[lvl]}'></i>{logic.RISK_LABELS[lvl]}</span>"
                for lvl in logic.RISK_ORDER) + "</div>",
            unsafe_allow_html=True,
        )
        st.page_link("page_more.py", label="About the risk levels", icon=":material/arrow_forward:")

with right:
    with ui.card("map"):
        ui.district_map(forecast, height=440)
        ui.legend()

col1, col2, col3 = st.columns(3, gap="medium")

with col1, ui.card("recent"):
    ui.card_title("Alerts this week")
    alerts = logic.alerts_this_week(forecast)
    if alerts.empty:
        st.markdown("<span class='am-muted'>No district has high or medium risk this week.</span>",
                    unsafe_allow_html=True)
    else:
        st.markdown("".join(
            f"<div class='am-row'><span>{html.escape(row.district)}<br/>"
            f"<span class='am-muted'>{html.escape(row.province)}</span></span>{ui.pill(row.level)}</div>"
            for row in alerts.head(4).itertuples()), unsafe_allow_html=True)
    st.page_link("page_alerts.py", label=f"View all ({len(alerts)})", icon=":material/arrow_forward:")

with col2, ui.card("weather"):
    weather = logic.load_weather(which).set_index("district")
    ui.card_title("Weather last week", me["district"])
    if me["district"] in weather.index:
        w = weather.loc[me["district"]]
        st.markdown(f"<div class='am-muted'>Hottest day</div><div class='am-big'>{w['hottest_c']:.0f}°C</div>",
                    unsafe_allow_html=True)
        a, b, c = st.columns(3)
        a.metric("Humidity", f"{w['humidity_pct']:.0f}%")
        b.metric("Wind", f"{w['wind_max_kmh']:.0f} km/h")
        c.metric("Rain", f"{w['rain_mm']:.0f} mm")
    st.caption(f"NASA POWER, {logic.nice_week(week['weather_start'], week['weather_end'])}")
    st.page_link("page_weather.py", label="All districts", icon=":material/arrow_forward:")

with col3, ui.card("fires"):
    fires = logic.fires_last_week(forecast)
    ui.card_title("Fires seen by satellite", "last week")
    a, b = st.columns(2)
    a.metric("Fires detected", f"{fires['fires']:,}")
    b.metric("Squares burned", f"{fires['squares']:,}")
    mine = int(fires["by_district"].get(me["district"], 0))
    st.markdown(f"In **{me['district']}**: {mine:,} fire{'s' if mine != 1 else ''}")
    st.caption(f"NASA FIRMS, {logic.nice_week(week['fires_start'], week['fires_end'])}")
    st.page_link("page_fires.py", label="See fires by district", icon=":material/arrow_forward:")
