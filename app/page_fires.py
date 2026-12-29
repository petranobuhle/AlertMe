"""Fire Detections: every fire NASA satellites saw last week (place, time, confidence), by district."""

import streamlit as st

import app_logic as logic
import app_ui as ui
from app_common import tester

me = tester()
info = logic.load_info()
which = ui.week_choice()
week = info[which]
forecast = ui.load_or_stop(logic.load_forecast, which)
detections = ui.load_or_stop(logic.load_detections, which)
fires = logic.fires_last_week(forecast)
period = logic.nice_week(week["fires_start"], week["fires_end"])

ui.header("Fire Detections", f"Fires seen by satellite {period}", info)

with ui.card("firecount"):
    a, b, c = st.columns(3)
    a.metric("Fires detected", f"{fires['fires']:,}")
    b.metric("11 km squares with fires", f"{fires['squares']:,}")
    c.metric("Districts with fires", f"{fires['districts']:,}")
    st.caption("Confirmed satellite detections from NASA FIRMS (VIIRS on NOAA-20), after removing mines, factories "
               "and low-confidence points. Satellites can miss small fires and fires under cloud. Burned area in "
               "hectares is not measured. These are observations, not forecasts.")

with ui.card("firemap"):
    ui.card_title("Where the fires were")
    ui.risk_map(forecast, key=f"fires_map_{which}", height=460, layer="fires", detections=detections)

with ui.card("firetable"):
    ui.card_title("All detections")
    districts = sorted(detections["district"].unique())
    pick = st.selectbox("District", ["All districts"] + districts, key="fires_district")
    shown = detections if pick == "All districts" else detections[detections["district"] == pick]
    if shown.empty:
        ui.empty_state("No fires detected", "NASA satellites saw no fires in this period.")
    else:
        st.dataframe(shown.sort_values(["date", "time"], ascending=False).rename(columns={
            "date": "Date", "time": "Time (Zimbabwe)", "lat": "Latitude", "lon": "Longitude", "district": "District",
            "province": "Province", "confidence": "Confidence"}), hide_index=True, width="stretch", height=380)
        st.caption("Confidence comes from NASA: High or Nominal (low-confidence points were removed).")

with ui.card("firedistricts"):
    ui.card_title("Fires by district")
    if fires["by_district"].empty:
        ui.empty_state("No fires detected", "No district had a satellite fire last week.")
    else:
        st.bar_chart(fires["by_district"].head(15), horizontal=True, color=ui.BUTTON)
