"""Feedback: understood? would you change how you clear land? what was confusing? rating 1-5."""

import streamlit as st

import app_logic as logic
import app_ui as ui
from app_common import save, tester

me = tester()
info = logic.load_info()
week = info[ui.week_choice()]

ui.header("Feedback", "Help us make AlertMe better", info)

with ui.card("feedback"):
    if st.session_state.get("feedback_sent"):
        st.success("Thank you! Your feedback was saved. You can send more below.")
    with st.form("feedback", clear_on_submit=True, border=False):
        understood = st.radio("Did you understand the alert?", logic.UNDERSTOOD, index=None, horizontal=True)
        would_change = st.radio("Would it make you change how you clear land?", logic.WOULD_CHANGE,
                                index=None, horizontal=True)
        confusing = st.text_area("What was confusing? (optional)", max_chars=logic.MAX_TEXT)
        rating = st.radio("How useful is AlertMe? (1 = not useful, 5 = very useful)", [1, 2, 3, 4, 5],
                          index=None, horizontal=True)
        sent = st.form_submit_button("Send feedback", type="primary", width="stretch")

if sent:
    errors = logic.feedback_errors(understood, would_change, confusing, rating)
    for error in errors:
        st.warning(error)
    if not errors and save("feedback", {
        "tester_key": me["key"], "role": me["role"], "district": me["district"],
        "week_shown": week["week_start"], "understood": understood, "would_change": would_change,
        "confusing": confusing.strip(), "rating": rating,
    }):
        st.session_state.feedback_sent = True
        st.rerun()
