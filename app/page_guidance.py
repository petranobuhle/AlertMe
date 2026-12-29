"""Guidance: what to do about veld fires, in English, with the Shona advice from the Shona alert."""

import streamlit as st

import app_logic as logic
import app_ui as ui
from app_common import tester

me = tester()
info = logic.load_info()
which = ui.week_choice()
forecast = ui.load_or_stop(logic.load_forecast, which)
level = logic.district_level(forecast, me["district"])
lang = ui.language()

ui.header("Guidance", "Simple steps to prevent veld fires", info)

tips, translated = logic.guidance_tips(lang)
if lang == "sn":
    with ui.card("shonaguidance"):
        ui.card_title("Advice in Shona", "from the Shona alert")
        _title, message = logic.fill_alert(logic.load_alert("sn"), me["district"], level)
        st.markdown(message)
    if not translated:
        st.info("The tips below are in English until a Shona speaker writes them in Shona.",
                icon=":material/translate:")

with ui.card("tips"):
    ui.card_title("Fire-safety tips")
    ui.tips(tips)
    st.caption("General fire-prevention advice. Follow your local leaders, AGRITEX officers and EMA.")

with ui.card("levelsmean"):
    ui.card_title("What the risk levels mean")
    ui.legend(vertical=True)
    st.caption("The forecast shows chances, not certainties. Low risk does not mean safe: always follow the "
               "fire rules.")
