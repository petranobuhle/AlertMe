"""Public page: notice, sign-in, risk map, Shona alert, feedback."""

import pydeck as pdk
import streamlit as st

import app_logic as logic
from app_common import privacy_salt, session_id, storage

store = storage()
info = logic.load_info()

# (5) The test notice, always first, on every screen
st.error(f"**{logic.NOTICE}**", icon="⚠️")
st.title("AlertMe: veld fire risk")
st.caption("Weekly fire-risk forecast for Zimbabwe from NASA satellite and weather data.")

if not store.saves_permanently:
    st.info("Running without a database: answers are not saved (local test mode).", icon="ℹ️")


def save(table: str, row: dict) -> bool:
    try:
        store.insert(table, row | {"session_id": session_id()})
        return True
    except Exception:
        st.error("Sorry, we couldn't save that just now. Please try again in a minute.")
        return False


# Count one visit per browser session
if not st.session_state.get("visit_logged"):
    st.session_state.visit_logged = save("visits", {"page": "public"})

# (1) Sign-in: name, role, district, consent. No password.
if "tester" not in st.session_state:
    salt = privacy_salt()
    if salt is None:
        st.error("The app isn't fully set up (privacy salt missing in secrets). Please contact the team.")
        st.stop()

    districts = logic.load_districts()
    district_names = districts["district"].tolist()
    provinces = dict(zip(districts["district"], districts["province"]))

    st.subheader("Sign in to test")
    with st.form("sign_in"):
        name = st.text_input("Your name", max_chars=logic.MAX_NAME)
        role = st.selectbox("Your role", logic.ROLES, index=None, placeholder="Choose your role")
        district = st.selectbox("Your district", district_names, index=None, placeholder="Choose your district",
                                format_func=lambda d: f"{d} ({provinces[d]})")
        st.markdown(
            "**What we collect and why:** your name, role and district, which pages you open, and your "
            "feedback. We use it only to improve this test of AlertMe. Your name is never shown in reports "
            "or downloads. You can ask us to delete your data at any time: [CONTACT DETAILS]."
        )
        consent = st.checkbox("I agree to take part in this test and for my answers to be stored as described.")
        submitted = st.form_submit_button("Sign in", type="primary", width="stretch")

    if submitted:
        errors = logic.sign_in_errors(name, role, district, consent)
        for error in errors:
            st.warning(error)
        if not errors:
            key = logic.tester_key(name, district, salt)
            row = {"tester_key": key, "name": name.strip(), "role": role, "district": district, "consent": True}
            if save("sign_ins", row):
                st.session_state.tester = {"key": key, "role": role, "district": district,
                                           "first_name": name.strip().split()[0]}
                st.rerun()
    st.stop()

tester = st.session_state.tester
top = st.columns([3, 1])
top[0].write(f"Signed in: **{tester['first_name']}**, {tester['role']}, {tester['district']}")
if top[1].button("Sign out", width="stretch"):
    for key in ["tester", "feedback_sent"]:
        st.session_state.pop(key, None)
    st.rerun()

# Which week to show: the latest forecast, or a fire-season example
latest, example = info["latest"], info["example"]
choice = st.radio(
    "Which week?",
    ["latest", "example"],
    format_func=lambda w: (f"Latest forecast: {latest['week_start']} to {latest['week_end']}" if w == "latest"
                           else f"{example['label']}: {example['week_start']} to {example['week_end']}"),
    horizontal=True,
)
week = info[choice]
forecast = logic.load_forecast(choice)
if choice == "example":
    st.warning(f"**{example['label']}.** This is a past week (September 2026), shown so you can see what the "
               "map looks like when many fires are expected. It is not this week's forecast.", icon="📅")

tab_map, tab_alert, tab_feedback = st.tabs(["Risk map", "Alert (Shona)", "Feedback"])

# (2) Risk map
with tab_map:
    squares = logic.square_polygons(forecast)
    layer = pdk.Layer("PolygonLayer", squares, get_polygon="polygon", get_fill_color="colour",
                      stroked=False, pickable=True)
    view = pdk.ViewState(latitude=-19.0, longitude=29.8, zoom=5.2)
    st.pydeck_chart(
        pdk.Deck(layers=[layer], initial_view_state=view,
                 tooltip={"html": "<b>{district}</b>, {province}<br/>Risk: <b>{risk_label}</b>"}),
        width="stretch", height=430,
    )
    st.markdown(
        "<span style='color:#c81e1e'>■</span> **High**  "
        "<span style='color:#f5961e'>■</span> **Medium**  "
        "<span style='color:#78af6e'>■</span> **Low**: each square is about 11 × 11 km. "
        "Tap a square to see its district.",
        unsafe_allow_html=True,
    )

    summary = logic.district_summary(forecast)
    mine = summary[summary["district"] == tester["district"]]
    if not mine.empty:
        row = mine.iloc[0]
        st.metric(f"Your district: {tester['district']}", logic.RISK_LABELS[row["level"]],
                  f"{row['high']} high, {row['medium']} medium of {row['squares']} squares", delta_color="off")

    st.markdown(f"**Districts with the most high-risk squares**, week of {week['week_start']}")
    top_districts = summary[(summary["high"] + summary["medium"]) > 0].head(10)
    if top_districts.empty:
        st.write("No district has high or medium risk squares this week.")
    else:
        st.dataframe(
            top_districts[["district", "province", "high", "medium", "level"]].assign(
                level=lambda d: d["level"].map(logic.RISK_LABELS)),
            hide_index=True, width="stretch",
        )

    with st.expander("How accurate is this?"):
        tested = info["tested_2024_2025"]
        st.write(
            f"In a test on 2024–2025 (years the model never saw), about **{tested['high_correct_%']:.0f}%** of "
            f"high-risk squares had a fire that week, and the high-risk squares included "
            f"**{tested['fires_caught_%']:.0f}%** of the squares that burned. Medium means a lower chance: about "
            f"**{tested['watch_correct_%']:.0f}%** of medium squares with no recent fire had one. The map shows "
            "chances, not certainties. In the rainy season (November–April) the model warns about very few "
            "fires."
        )

# (3) Shona alert (text written in app/content/alert_sn.toml)
with tab_alert:
    level = logic.district_level(forecast, tester["district"])
    title, message = logic.fill_alert(logic.load_alert(), tester["district"], level)
    st.caption(f"Alert for {tester['district']}, week of {week['week_start']} "
               f"(risk level: {logic.RISK_LABELS.get(level, 'unknown')})")
    with st.container(border=True):
        st.subheader(title)
        st.markdown(message)

# (4) Feedback
with tab_feedback:
    if st.session_state.get("feedback_sent"):
        st.success("Thank you! Your feedback was saved. You can send more below.")
    with st.form("feedback", clear_on_submit=True):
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
            "tester_key": tester["key"], "role": tester["role"], "district": tester["district"],
            "week_shown": week["week_start"], "understood": understood, "would_change": would_change,
            "confusing": confusing.strip(), "rating": rating,
        }):
            st.session_state.feedback_sent = True
            st.rerun()
