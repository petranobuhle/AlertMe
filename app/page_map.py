"""Fire Risk Map (Mepu): district colours, or the 11 km squares for more detail."""

import streamlit as st

import app_logic as logic
import app_ui as ui
from app_common import tester

me = tester()
info = logic.load_info()
which = ui.week_choice()
week = info[which]
forecast = logic.load_forecast(which)

ui.header("Fire Risk Map", f"Week of {logic.nice_week(week['week_start'], week['week_end'])}", info)

with ui.card("bigmap"):
    squares = st.toggle("Show 11 km squares (more detail)")
    if squares:
        ui.square_map(forecast, height=560)
        st.caption("Each square is about 11 × 11 km. Tap a square to see its district.")
    else:
        ui.district_map(forecast, height=560)
        st.caption(f"A district is High if at least {logic.DISTRICT_SHARE:.0%} of its squares are high risk, "
                   f"Medium if at least {logic.DISTRICT_SHARE:.0%} are high or medium. Grey: town areas. "
                   "Tap a district for details.")
    ui.legend()

summary = logic.district_summary(forecast)
left, right = st.columns([1, 2], gap="medium")
with left, ui.card("mydistrict"):
    row = summary[summary["district"] == me["district"]]
    if not row.empty:
        row = row.iloc[0]
        st.metric(f"Your district: {me['district']}", logic.RISK_LABELS[row["level"]],
                  f"{row['high']} high, {row['medium']} medium of {row['squares']} squares", delta_color="off")
with right, ui.card("districts"):
    ui.card_title("Districts with the most high-risk squares")
    top = summary[(summary["high"] + summary["medium"]) > 0].head(10)
    if top.empty:
        st.write("No district has high or medium risk squares this week.")
    else:
        st.dataframe(top[["district", "province", "high", "medium", "level"]].assign(
            level=lambda d: d["level"].map(logic.RISK_LABELS)), hide_index=True, width="stretch")
