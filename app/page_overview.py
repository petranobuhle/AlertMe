"""Overview (Home): green banner, number cards, clickable district map, alert card, recent alerts,
weather, satellite fires and farmer guidance. Everything comes from the files in app/data/."""

import html

import streamlit as st

import app_logic as logic
import app_ui as ui
from app_common import tester

me = tester()
info = logic.load_info()
which = ui.week_choice()
week = info[which]
forecast = ui.load_or_stop(logic.load_forecast, which)
weather = ui.load_or_stop(logic.load_weather, which)
detections = ui.load_or_stop(logic.load_detections, which)
level = logic.district_level(forecast, me["district"])
lang = ui.language()
alert = logic.load_alert(lang)
alerts = logic.alerts_this_week(forecast)
week_text = logic.nice_week(week["week_start"], week["week_end"])



def alert_card(key: str) -> None:
    """The alert card, in Shona or English (text from app/content/alert_*.toml)."""
    with st.container(key=key):
        st.markdown(f"<h3>{ui.icon('warning', 24)} "
                    f"{html.escape(logic.fill_text(alert, 'card_title', me['district'], level))}</h3>",
                    unsafe_allow_html=True)
        st.markdown(logic.fill_text(alert, "card_text", me["district"], level))
        st.markdown(f"**{me['district']}** ({week_text}): {ui.pill(level)} "
                    f"{html.escape(logic.RISK_WORDS[level])}", unsafe_allow_html=True)
        st.page_link("page_map.py", label=logic.fill_text(alert, "button", me["district"], level),
                     icon=":material/map:")


ui.phone_bar()
ui.banner(me, forecast, alert, len(alerts))
ui.week_row(info)
ui.my_risk(me, forecast, week_text)
alert_card("alertcard_phone")  # phones: near the top (columns put the right column last on phones)
ui.stat_cards(forecast, week)

left, right = st.columns([3, 2], gap="medium")

with left, ui.card("map"):  # the main map, as in the design
    head, link = st.columns([3, 1], vertical_alignment="center")
    with head:
        ui.card_title("Veld Fire Risk Map")
        st.caption(f"Forecast for the week {week_text}. Click a district for details.")
    link.page_link("page_map.py", label="Full map", icon=":material/open_in_full:")
    clicked = ui.risk_map(forecast, key=f"overview_map_{which}", height=430)
    ui.legend()
    if clicked:
        ui.district_panel(forecast, weather, clicked)

with right:
    alert_card("alertcard")  # computers: beside the map (phones show it near the top instead)
    ui.phone_tiles()
    with ui.card("recentalerts"):
        ui.card_title("Recent alerts", f"week of {week_text}")
        if alerts.empty:
            ui.empty_state("No alerts this week", "No district has high or medium risk this week. "
                           "Low risk: still follow the fire rules.")
        else:
            for row in alerts.head(5).itertuples():
                st.markdown(
                    f"<div class='am-row'><span><b>{html.escape(row.district)}</b>, {html.escape(row.province)}"
                    f"<br><span class='am-muted'>{row.high} high and {row.medium} medium of {row.squares} squares"
                    f"</span></span>{ui.pill(row.level)}</div>", unsafe_allow_html=True)
        st.page_link("page_alerts.py", label="All alerts and alert history", icon=":material/arrow_forward:")

fires_col, weather_col, guide_col = st.columns([5, 3, 4], gap="medium")

with fires_col, ui.card("fires"):
    fires = logic.fires_last_week(forecast)
    previous = (week.get("previous_week") or {}).get("fires")
    ui.card_title("Latest Satellite Detections", logic.nice_week(week["fires_start"], week["fires_end"]))
    change = logic.change_text(fires["fires"], previous)
    st.markdown(f"<span class='am-big'>{fires['fires']:,}</span> fires in **{fires['squares']:,}** squares of "
                f"about 11 km <span class='am-muted'>{html.escape(change)}</span>", unsafe_allow_html=True)
    if detections.empty:
        ui.empty_state("No fires detected", "NASA satellites saw no fires last week.")
    else:
        latest = detections.sort_values(["date", "time"], ascending=False).head(5)
        st.dataframe(latest[["district", "date", "time", "confidence"]].rename(columns=str.title),
                     hide_index=True, width="stretch")
    st.caption("Confirmed detections from NASA FIRMS satellites.")
    st.page_link("page_fires.py", label="View all detections", icon=":material/arrow_forward:")

with weather_col, ui.card("weather"):
    national = logic.national_weather(weather)
    ui.card_title("Weather", "Zimbabwe average, last week")
    st.markdown(
        "<div class='am-weather'>"
        f"<div><b>{ui.icon('sun', 22, ui.BUTTON)}{national['hottest_c']:.0f}°C</b><small>Hottest day</small></div>"
        f"<div><b>{ui.icon('drop', 22, ui.GREEN_2)}{national['humidity_pct']:.0f}%</b><small>Humidity</small></div>"
        f"<div><b>{ui.icon('wind', 22, ui.GREEN_2)}{national['wind_max_kmh']:.0f} km/h</b>"
        "<small>Strongest wind</small></div>"
        f"<div><b>{ui.icon('rain', 22, ui.GREEN_2)}{national['rain_mm']:.0f} mm</b><small>Rain (week)</small></div>"
        "</div>", unsafe_allow_html=True)
    mine = weather[weather["district"] == me["district"]]
    if not mine.empty:
        w = mine.iloc[0]
        st.markdown(f"<span class='am-muted'>{html.escape(me['district'])}: hottest {w['hottest_c']:.0f}°C, "
                    f"wind {w['wind_max_kmh']:.0f} km/h, humidity {w['humidity_pct']:.0f}%, "
                    f"rain {w['rain_mm']:.0f} mm</span>", unsafe_allow_html=True)
    st.caption(f"Measured by NASA POWER, {logic.nice_week(week['weather_start'], week['weather_end'])}. "
               "Not a weather forecast.")

with guide_col, ui.card("guidance"):
    tips, _translated = logic.guidance_tips(lang)
    ui.card_title("Farmer Guidance")
    st.markdown(ui.picture("fireguard", "am-photo am-photo-short"), unsafe_allow_html=True)
    ui.tips(tips[:3])
    st.page_link("page_guidance.py", label="View all guidance", icon=":material/arrow_forward:")

with ui.card("feedbackcta"):
    text_col, link_col = st.columns([3, 1], vertical_alignment="center")
    text_col.markdown("**Tell us what you think.** Was this week's alert clear? Would it change how you clear "
                      "land? Your answers help us improve AlertMe.")
    with link_col:
        st.page_link("page_feedback.py", label="Give feedback", icon=":material/rate_review:")
