"""Satellite Fires: fires NASA satellites saw last week, by district."""

import streamlit as st

import app_logic as logic
import app_ui as ui
from app_common import tester

me = tester()
info = logic.load_info()
which = ui.week_choice()
week = info[which]
forecast = logic.load_forecast(which)
fires = logic.fires_last_week(forecast)

ui.header("Satellite Fires", f"Fires seen {logic.nice_week(week['fires_start'], week['fires_end'])}", info)

with ui.card("firecount"):
    a, b, c = st.columns(3)
    a.metric("Fires detected", f"{fires['fires']:,}")
    b.metric("11 km squares burned", f"{fires['squares']:,}")
    c.metric("Districts with fires", f"{fires['districts']:,}")
    st.caption("From NASA FIRMS (VIIRS satellite), after removing mines, factories and low-confidence points. "
               "Satellites can miss small fires and fires under cloud. Burned area in hectares is not measured.")

with ui.card("firedistricts"):
    ui.card_title("Fires by district")
    if fires["by_district"].empty:
        st.write("No fires were detected last week.")
    else:
        st.bar_chart(fires["by_district"].head(15), horizontal=True, color="#e4641c")
