"""Private dashboard for the AlertMe team (password from Streamlit secrets)."""

import hmac

import pandas as pd
import streamlit as st

import app_logic as logic
from app_common import secrets, storage

st.title("Team dashboard")

password = secrets().get("dashboard", {}).get("password")
if not password:
    st.error("No dashboard password is set. Add it to Streamlit secrets under [dashboard] password = \"...\".")
    st.stop()

if not st.session_state.get("dashboard_ok"):
    with st.form("dashboard_login"):
        typed = st.text_input("Dashboard password", type="password")
        if st.form_submit_button("Open dashboard", type="primary"):
            if hmac.compare_digest(typed.encode(), password.encode()):  # constant-time comparison
                st.session_state.dashboard_ok = True
                st.rerun()
            st.error("Wrong password.")
    st.stop()

if st.button("Lock dashboard"):
    st.session_state.dashboard_ok = False
    st.rerun()

store = storage()
if not store.can_read:
    st.error("The secret Supabase key is missing from Streamlit secrets, so the dashboard can't read data.")
    st.stop()
if not store.saves_permanently:
    st.info("Local test mode: showing only answers given since the app started (nothing is saved).")


@st.cache_data(ttl=60, show_spinner="Loading data...")
def load(table: str) -> pd.DataFrame:
    return store.fetch(table)


columns = {
    "sign_ins": ["created_at", "tester_key", "name", "role", "district"],
    "visits": ["created_at", "session_id", "page"],
    "feedback": ["created_at", "tester_key", "role", "district", "week_shown", "understood",
                 "would_change", "confusing", "rating"],
}
try:
    data = {t: load(t) for t in columns}
except Exception as error:
    st.error(f"Couldn't read from the database: {error}")
    st.stop()
data = {t: (df if not df.empty else pd.DataFrame(columns=columns[t])) for t, df in data.items()}
sign_ins, visits, feedback = data["sign_ins"], data["visits"], data["feedback"]
st.caption("Refreshes every minute.")

numbers = logic.summarise(sign_ins, visits, feedback)
row1, row2 = st.columns(2), st.columns(2)
row1[0].metric("Total sign-ins", numbers["sign_ins"])
row1[1].metric("Unique testers", numbers["unique_testers"])
row2[0].metric("Understood the alert",
               "–" if numbers["understood_%"] is None else f"{numbers['understood_%']:.0f}%",
               f"of {numbers['feedback']} answers", delta_color="off")
row2[1].metric("Average rating", "–" if numbers["average_rating"] is None else f"{numbers['average_rating']:.1f} / 5")

st.subheader("Visits per day")
per_day = logic.visits_per_day(visits)
if per_day.empty:
    st.write("No visits yet.")
else:
    st.bar_chart(per_day, width="stretch", height=220)

st.subheader("Testers by role")
st.bar_chart(logic.testers_by(sign_ins, "role"), horizontal=True, width="stretch", height=200)
st.subheader("Testers by district")
st.dataframe(logic.testers_by(sign_ins, "district"), width="stretch")

st.subheader("What was confusing")
comments = feedback[feedback["confusing"].fillna("").str.strip() != ""]
if comments.empty:
    st.write("No comments yet.")
else:
    st.dataframe(comments[["created_at", "role", "district", "rating", "confusing"]].sort_values(
        "created_at", ascending=False), hide_index=True, width="stretch")

st.subheader("Download (names removed)")
st.download_button("Feedback CSV", logic.anonymised_csv(feedback), "alertme_feedback.csv", "text/csv",
                   width="stretch")
st.download_button("Sign-ins CSV", logic.anonymised_csv(sign_ins), "alertme_sign_ins.csv", "text/csv",
                   width="stretch")
st.caption("Testers appear only as a code (tester_key). The same person always gets the same code.")
