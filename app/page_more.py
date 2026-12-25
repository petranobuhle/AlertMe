"""About (More on phones): links for phones, how accurate the forecast is, data sources, sign out."""

import streamlit as st

import app_logic as logic
import app_ui as ui
from app_common import tester

me = tester()
info = logic.load_info()
tested = info["tested_2024_2025"]

ui.header("About AlertMe", "How the forecast works and how accurate it is", info)

with ui.card("morelinks"):
    st.page_link("page_fires.py", label="Satellite fires last week", icon=":material/local_fire_department:")
    st.page_link("page_feedback.py", label="Give feedback", icon=":material/rate_review:")

with ui.card("accuracy"):
    ui.card_title("How accurate is this?")
    st.markdown(
        f"- **High**: in a test on 2024–2025 (years the model never saw), about **{tested['high_correct_%']:.0f}%** "
        f"of high-risk squares had a fire that week. The high-risk squares included "
        f"**{tested['fires_caught_%']:.0f}%** of all squares that burned.\n"
        f"- **Medium**: a lower chance. About **{tested['watch_correct_%']:.0f}%** of medium squares with no "
        "recent fire had one.\n"
        "- **Low**: fires are less likely, but still possible.\n\n"
        "The map shows chances, not certainties. In the rainy season (November–April) it warns about very "
        "few fires."
    )

with ui.card("sources"):
    ui.card_title("Where the data comes from")
    st.markdown(
        "- Fires: NASA FIRMS, VIIRS satellites.\n"
        "- Weather: NASA POWER.\n"
        "- District boundaries: geoBoundaries / ZIMSTAT (CC BY 3.0 IGO).\n"
        f"- Forecast updated {logic.nice_date(info['generated'])}."
    )

with ui.card("account"):
    st.write(f"Signed in as **{me['first_name']}**, {me['role']}, {me['district']}")
    if st.button("Sign out", width="stretch"):
        for key in ["tester", "feedback_sent"]:
            st.session_state.pop(key, None)
        st.rerun()

# Small link for the AlertMe team. The dashboard page asks for its own password.
st.page_link("page_dashboard.py", label="Team login", icon=":material/lock:")
