"""AlertMe test website. Start it from the project folder:

    .venv\\Scripts\\streamlit run app\\streamlit_app.py

This file is the "router": it draws what every page shares (test notice, sidebar on computers,
bottom bar on phones), shows the public homepage or the sign-in form to visitors, then runs the
page the tester chose.
"""

import streamlit as st

import app_logic as logic
import app_home as home
import app_ui as ui
from app_common import save, storage

st.set_page_config(page_title="AlertMe: veld fire alerts (test)", page_icon=":material/local_fire_department:",
                   layout="wide")

PUBLIC = [st.Page(file, title=label, icon=icon, default=(file == "page_overview.py"))
          for file, label, _shona, icon in ui.NAV]
DASHBOARD = st.Page("page_dashboard.py", title="Team dashboard", icon=":material/lock:", url_path="dashboard")
page = st.navigation(PUBLIC + [DASHBOARD], position="hidden")  # our own menus replace Streamlit's

if page.url_path == DASHBOARD.url_path:  # private side: its own password check, no tester sign-in
    page.run()
    st.stop()

ui.apply_style()
ui.notice()  # (5) always first

if not storage().saves_permanently:
    st.info("Running without a database: answers are not saved (local test mode).", icon=":material/info:")

if not st.session_state.get("visit_logged"):  # count one visit per browser session
    st.session_state.visit_logged = save("visits", {"page": "public"})

if "tester" not in st.session_state:  # visitors: public homepage, or the sign-in form
    if st.session_state.get("signing_in"):
        home.top_nav(home=False)
        ui.sign_in_form()
    else:
        home.landing()
    st.stop()

after = st.session_state.pop("after_sign_in", None)  # e.g. "Explore Risk Map" on the homepage
if after:
    st.switch_page(after)

forecast = logic.load_forecast(ui.week_choice())
current = next(file for file, label, *_ in ui.NAV if label == page.title)
ui.sidebar(current, st.session_state.tester, len(logic.alerts_this_week(forecast)))
ui.bottom_nav(current)
page.run()
