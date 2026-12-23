"""AlertMe test website. Start it from the project folder:

    .venv\\Scripts\\streamlit run app\\streamlit_app.py
"""

import streamlit as st

st.set_page_config(page_title="AlertMe: fire risk (test)", page_icon="🔥", layout="centered")

page = st.navigation([
    st.Page("page_public.py", title="Fire risk", icon="🔥", url_path="risk", default=True),
    st.Page("page_dashboard.py", title="Team dashboard", icon="🔒", url_path="dashboard"),
])
page.run()
