"""Weather: last week's measured weather per district (the days the forecast used), and what it means for fire."""

import streamlit as st

import app_logic as logic
import app_ui as ui
from app_common import tester

me = tester()
info = logic.load_info()
which = ui.week_choice()
week = info[which]
weather = ui.load_or_stop(logic.load_weather, which)
period = logic.nice_week(week["weather_start"], week["weather_end"])

ui.header("Weather", f"Measured weather, {period}", info)

with ui.card("myweather"):
    ui.card_title(me["district"], "your district")
    mine = weather[weather["district"] == me["district"]]
    if mine.empty:
        ui.empty_state("No weather for this district", "NASA POWER had no data for it this week.")
    else:
        w = mine.iloc[0]
        a, b, c, d = st.columns(4)
        a.metric("Hottest day", f"{w['hottest_c']:.0f}°C")
        b.metric("Humidity (average)", f"{w['humidity_pct']:.0f}%")
        c.metric("Strongest wind", f"{w['wind_max_kmh']:.0f} km/h")
        d.metric("Rain (total)", f"{w['rain_mm']:.0f} mm")
    st.caption("Last week's weather from NASA POWER (about 50 km squares), the days the forecast used. "
               "It is not a live weather report or a weather forecast.")

with ui.card("weathermeaning"):
    ui.card_title("How weather affects fire")
    st.markdown(
        f"- {ui.icon('sun', 18, ui.BUTTON)} **Heat** dries grass and crop residue, so it catches fire easily.\n"
        f"- {ui.icon('drop', 18, ui.GREEN_2)} **Low humidity** (dry air) helps fires start and keep burning.\n"
        f"- {ui.icon('wind', 18, ui.GREEN_2)} **Wind** spreads fires fast and carries sparks over fireguards.\n"
        f"- {ui.icon('rain', 18, ui.GREEN_2)} **Rain** wets the grass and lowers the risk for a while.\n\n"
        "The forecast model looked at these, together with soil moisture, rain over past months, recent and nearby "
        "fires, how often each area burned in past years, and the time of year.",
        unsafe_allow_html=True)

with ui.card("weatherextremes"):
    ui.card_title("Last week across Zimbabwe")
    hottest = weather.nlargest(3, "hottest_c")
    driest = weather.nsmallest(3, "humidity_pct")
    windiest = weather.nlargest(3, "wind_max_kmh")
    a, b, c = st.columns(3)
    a.markdown("**Hottest**<br>" + "<br>".join(f"{r.district}: {r.hottest_c:.0f}°C" for r in hottest.itertuples()),
               unsafe_allow_html=True)
    b.markdown("**Driest air**<br>" + "<br>".join(f"{r.district}: {r.humidity_pct:.0f}%" for r in driest.itertuples()),
               unsafe_allow_html=True)
    c.markdown("**Windiest**<br>" + "<br>".join(f"{r.district}: {r.wind_max_kmh:.0f} km/h"
                                                 for r in windiest.itertuples()), unsafe_allow_html=True)

with ui.card("allweather"):
    ui.card_title("All districts")
    st.dataframe(
        weather.rename(columns={"district": "District", "hottest_c": "Hottest °C", "humidity_pct": "Humidity %",
                                "wind_max_kmh": "Wind km/h", "rain_mm": "Rain mm"}),
        hide_index=True, width="stretch",
    )
