"""Alerts: the full alert for the tester's district (Shona or English), every district on alert this
week with what to do, and the alert history for every forecast week we have."""

import html

import streamlit as st

import app_logic as logic
import app_ui as ui
from app_common import tester

ACTION = {
    "high": "Do not burn. Make sure fireguards are clear and report any fire at once.",
    "medium": "Avoid burning. If you must burn, warn neighbours and have people and water ready.",
}

me = tester()
info = logic.load_info()
which = ui.week_choice()
week = info[which]
forecast = ui.load_or_stop(logic.load_forecast, which)
level = logic.district_level(forecast, me["district"])
week_text = logic.nice_week(week["week_start"], week["week_end"])

ui.header("Alerts", f"Forecast for the week {week_text}", info)

title, message = logic.fill_alert(logic.load_alert(ui.language()), me["district"], level)
with ui.card("shona"):
    st.caption(f"Alert for {me['district']} ({logic.LANGUAGES[ui.language()]}). "
               f"Risk level: {logic.RISK_WORDS.get(level, 'unknown')}")
    st.subheader(title)
    st.markdown(message)

with ui.card("alertlist"):
    alerts = logic.alerts_this_week(forecast)
    ui.card_title("Districts on alert this week", f"{ui.plural(len(alerts), 'district')}, {week_text}")
    if alerts.empty:
        ui.empty_state("No alerts this week", "No district has high or medium risk. "
                       "Low risk: still follow the fire rules.")
    for row in alerts.itertuples():
        st.markdown(
            f"<div class='am-row'><span><b>{html.escape(row.district)}</b>, {html.escape(row.province)} "
            f"<span class='am-muted'>({row.high} high, {row.medium} medium of {row.squares} squares)</span><br>"
            f"<span class='am-muted'>{html.escape(logic.RISK_WORDS[row.level])}. {ACTION[row.level]}</span></span>"
            f"{ui.pill(row.level)}</div>", unsafe_allow_html=True)

with ui.card("history"):
    history = ui.load_or_stop(logic.load_history)
    weeks = sorted(history["week_start"].unique(), reverse=True)
    ui.card_title("Alert history", ui.plural(len(weeks), "forecast week"))
    st.caption("Every week AlertMe has a saved forecast for. Weeks without a saved forecast are not shown.")
    chosen = st.selectbox("Forecast week", weeks, key="history_week",
                          format_func=lambda w: logic.nice_week(w, logic.week_end(w)))
    shown = history[(history["week_start"] == chosen) & history["level"].isin(["high", "medium"])]
    counts = history[history["week_start"] == chosen]["level"].value_counts()
    st.markdown(" &nbsp; ".join(f"{ui.pill(lv)} {ui.plural(int(counts.get(lv, 0)), 'district')}"
                               for lv in logic.RISK_ORDER),
                unsafe_allow_html=True)
    if shown.empty:
        ui.empty_state("No alerts that week", "Every district was low risk.")
    else:
        st.dataframe(shown[["district", "province", "level", "high", "medium", "fires_last_week"]].assign(
            level=lambda d: d["level"].map(logic.RISK_WORDS)).rename(columns={
                "fires_last_week": "satellite fires the week before"}), hide_index=True, width="stretch")
