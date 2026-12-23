"""Weather (Mamiro): last week's weather per district, the same days the forecast used."""

import streamlit as st

import app_logic as logic
import app_ui as ui
from app_common import tester

me = tester()
info = logic.load_info()
which = ui.week_choice()
week = info[which]
weather = logic.load_weather(which)
period = logic.nice_week(week["weather_start"], week["weather_end"])

ui.header("Weather", f"Last week's weather, {period}", info)

with ui.card("myweather"):
    ui.card_title(me["district"])
    mine = weather[weather["district"] == me["district"]]
    if not mine.empty:
        w = mine.iloc[0]
        a, b, c, d = st.columns(4)
        a.metric("Hottest day", f"{w['hottest_c']:.0f}°C")
        b.metric("Humidity (average)", f"{w['humidity_pct']:.0f}%")
        c.metric("Strongest wind", f"{w['wind_max_kmh']:.0f} km/h")
        d.metric("Rain (total)", f"{w['rain_mm']:.0f} mm")
    st.caption("Hot, dry and windy weather makes fires spread more easily. This is last week's weather from "
               "NASA POWER (about 50 km squares), the days the forecast used. It is not a live weather report.")

with ui.card("allweather"):
    ui.card_title("All districts")
    st.dataframe(
        weather.rename(columns={"district": "District", "hottest_c": "Hottest °C", "humidity_pct": "Humidity %",
                                "wind_max_kmh": "Wind km/h", "rain_mm": "Rain mm"}),
        hide_index=True, width="stretch",
    )
