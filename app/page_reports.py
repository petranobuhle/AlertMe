"""Reports: download this week's fire-risk report, the satellite detections and the alert history as CSV."""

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
history = ui.load_or_stop(logic.load_history)
report = logic.district_report(forecast, weather, week)
week_start = week["week_start"]

ui.header("Reports", "Download AlertMe data (CSV files open in Excel or Google Sheets)", info)

with ui.card("riskreport"):
    ui.card_title("Fire-risk report by district", logic.nice_week(week_start, week["week_end"]))
    st.write("Each district's risk level, its high and medium 11 km squares, satellite fires last week and "
             "last week's weather.")
    st.dataframe(report.head(8), hide_index=True, width="stretch")
    st.download_button("Download the district report", logic.to_csv(report),
                       f"alertme_risk_by_district_{week_start}.csv", "text/csv", type="primary", width="stretch")

with ui.card("detectionsreport"):
    ui.card_title("Satellite fire detections", logic.nice_week(week["fires_start"], week["fires_end"]))
    st.write(f"{len(detections):,} fires seen by NASA satellites, with place, time and confidence.")
    st.download_button("Download the detections", logic.to_csv(detections),
                       f"alertme_satellite_fires_{week['fires_start']}_to_{week['fires_end']}.csv", "text/csv",
                       width="stretch")

with ui.card("historyreport"):
    ui.card_title("Alert history", f"{history['week_start'].nunique()} forecast weeks")
    st.write("Every district's level for every week AlertMe has a saved forecast for.")
    st.download_button("Download the alert history", logic.to_csv(history), "alertme_alert_history.csv",
                       "text/csv", width="stretch")

st.caption(f"Forecasts are experimental: {logic.NOTICE}")
