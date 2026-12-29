"""Settings: language, your profile (as given at sign-in), and sign out."""

import html

import streamlit as st

import app_logic as logic
import app_ui as ui
from app_common import tester

me = tester()
info = logic.load_info()

ui.header("Settings", "Language and your profile", info)

with ui.card("languagesettings"):
    ui.card_title("Language")
    st.write("Alerts, greetings and guidance are shown in this language. Menus stay in English.")
    ui.language_switch("language_settings")

with ui.card("profile"):
    ui.card_title("Your profile")
    st.markdown(
        f"<div class='am-user'><div class='am-avatar'>{html.escape(ui.initials(me))}</div><div>"
        f"<b>{html.escape(me['first_name'])}</b><br><span class='am-muted'>{html.escape(me['role'])}, "
        f"{html.escape(me['district'])}</span></div></div>", unsafe_allow_html=True)
    st.caption("To change your district, sign out and sign in again with the new district.")

with ui.card("notifications"):
    ui.card_title("Notifications", "not available yet")
    st.write("AlertMe can't send SMS, WhatsApp or email alerts yet: that needs a messaging service we "
             "don't have. For now, open AlertMe each Monday for the new forecast.")

with ui.card("signout"):
    if st.button("Sign out", key="settings_sign_out", width="stretch"):
        for key in ["tester", "feedback_sent"]:
            st.session_state.pop(key, None)
        st.rerun()
