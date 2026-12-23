"""Alerts: the full Shona alert for the tester's district, and every district on alert."""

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

ui.header("Alerts", f"Week of {logic.nice_week(week['week_start'], week['week_end'])}", info)

title, message = logic.fill_alert(logic.load_alert(), me["district"], level)
with ui.card("shona"):
    st.caption(f"Alert for {me['district']} (risk level: {logic.RISK_LABELS.get(level, 'unknown')})")
    st.subheader(title)
    st.markdown(message)

with ui.card("alertlist"):
    alerts = logic.alerts_this_week(forecast)
    ui.card_title("Districts on alert this week", f"{len(alerts)} districts")
    if alerts.empty:
        st.write("No district has high or medium risk this week.")
    else:
        st.dataframe(alerts[["district", "province", "level", "high", "medium", "squares"]].assign(
            level=lambda d: d["level"].map(logic.RISK_LABELS)), hide_index=True, width="stretch")
