"""Risk Map: clickable districts, risk-level filter, three layers (districts, 11 km squares,
last week's satellite fires), and details for the district chosen."""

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

ui.header("Fire Risk Map", f"Forecast for the week {logic.nice_week(week['week_start'], week['week_end'])}", info)

with ui.card("bigmap"):
    controls = st.columns([3, 2], vertical_alignment="bottom")
    layer = controls[0].segmented_control("Map layer", list(ui.LAYERS), default="districts", key="map_layer",
                                          format_func=ui.LAYERS.get) or "districts"
    levels = controls[1].pills("Risk levels shown", logic.RISK_ORDER, selection_mode="multi",
                               default=logic.RISK_ORDER, key="map_levels", format_func=logic.RISK_LABELS.get)
    clicked = ui.risk_map(forecast, key=f"big_map_{which}_{layer}", height=560, layer=layer, levels=levels,
                          detections=detections)
    if layer == "fires":
        st.caption(f"Each red dot is one fire seen by NASA satellites "
                   f"{logic.nice_week(week['fires_start'], week['fires_end'])} ({len(detections):,} in all). "
                   "These are real detections, not forecasts.")
    else:
        ui.legend()
        st.caption(f"A district is High if at least {logic.DISTRICT_SHARE:.0%} of its 11 km squares are high risk, "
                   f"Medium if at least {logic.DISTRICT_SHARE:.0%} are high or medium. Grey: town areas, or levels "
                   "switched off above. Use + and − or pinch to zoom. Click a district for details.")

districts = logic.load_districts()["district"].tolist()
chosen = clicked or me["district"]
left, right = st.columns([2, 3], gap="medium")
with left, ui.card("mydistrict"):
    ui.card_title("District details", "clicked on the map" if clicked else "your district")
    picked = st.selectbox("Choose a district", districts, index=districts.index(chosen) if chosen in districts else 0,
                          key=f"map_district_{chosen}")
    ui.district_panel(forecast, weather, picked)
with right, ui.card("districts"):
    summary = logic.district_summary(forecast)
    shown = summary[summary["level"].isin(levels or [])]
    ui.card_title("Districts by risk", f"{len(shown)} shown")
    if shown.empty:
        ui.empty_state("No districts to show", "Choose at least one risk level above.")
    else:
        st.dataframe(shown[["district", "province", "level", "high", "medium", "squares"]].assign(
            level=lambda d: d["level"].map(logic.RISK_WORDS)), hide_index=True, width="stretch", height=320)
