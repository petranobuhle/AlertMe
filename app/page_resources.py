"""Resources: where AlertMe's data comes from, how the forecast is made, and who to contact about fires."""

import streamlit as st

import app_logic as logic
import app_ui as ui
from app_common import tester

me = tester()
info = logic.load_info()

ui.header("Resources", "Data sources, how it works, and where to get help", info)

with ui.card("howitworks"):
    ui.card_title("How AlertMe works")
    st.markdown(
        "1. **Monitor:** NASA satellites (VIIRS) record fires across Zimbabwe every day.\n"
        "2. **Predict:** every Monday a machine-learning model (a random forest) estimates each 11 km square's "
        "chance of fire that week from recent and nearby fires, how often it burned in past years, last week's "
        "weather, soil moisture, rain over past months and the time of year.\n"
        "3. **Alert:** squares and districts are marked High, Medium or Low, and alerts are written in Shona "
        "and English.\n"
        "4. **Act:** farmers, AGRITEX and EMA officers use the alerts to plan fire prevention.")

with ui.card("datasources"):
    ui.card_title("Data sources")
    st.markdown(
        "- [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/): satellite fire detections.\n"
        "- [NASA POWER](https://power.larc.nasa.gov/): daily weather (temperature, humidity, wind, rain).\n"
        "- [geoBoundaries](https://www.geoboundaries.org/): district boundaries (CC BY 3.0 IGO).\n"
        f"- Forecast files last updated {logic.nice_date(info['generated'])}.\n"
        f"- {ui.PICTURE_NOTE}")

with ui.card("help"):
    ui.card_title("Who to contact about fires")
    st.markdown(ui.picture("extension-officer", "am-photo am-photo-short"), unsafe_allow_html=True)
    st.markdown(
        "- **An uncontrolled fire:** your local leaders and neighbours first, then EMA "
        "([Environmental Management Agency](https://www.ema.co.zw/)).\n"
        "- **Advice on clearing land without burning:** your AGRITEX extension officer.\n"
        "- **Fire-safety tips:** see the Guidance page.")
    st.page_link("page_guidance.py", label="Open Guidance", icon=":material/menu_book:")
