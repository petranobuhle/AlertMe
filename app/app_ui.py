"""The look of the website: colours, cards, sidebar, mobile bottom bar, header, sign-in, maps.

Every public page uses these, so they all look the same. The pages themselves (page_*.py)
only decide *what* to show.
"""

import html

import pydeck as pdk
import streamlit as st

import app_logic as logic
from app_common import privacy_salt, save

GREEN = "#12291f"  # sidebar and alert card
ORANGE = "#e4641c"  # alert card on phones

# Pages in the menu: (file, English label for the sidebar, Shona label for the phone bar, icon)
NAV = [
    ("page_overview.py", "Overview", "Kumba", ":material/home:"),
    ("page_map.py", "Fire Risk Map", "Mepu", ":material/map:"),
    ("page_alerts.py", "Alerts", "Alerts", ":material/notifications:"),
    ("page_weather.py", "Weather", "Mamiro", ":material/partly_cloudy_day:"),
    ("page_fires.py", "Satellite Fires", None, ":material/local_fire_department:"),
    ("page_feedback.py", "Feedback", None, ":material/rate_review:"),
    ("page_more.py", "About", "Zvimwe", ":material/menu:"),
]

CSS = f"""
<style>
/* page background and width */
.stApp {{ background: #f4f3ef; }}
.block-container {{ padding-top: 1.2rem; max-width: 1200px; }}
header[data-testid="stHeader"] {{ background: transparent; }}

/* dark green sidebar */
section[data-testid="stSidebar"] {{ background: {GREEN}; }}
section[data-testid="stSidebar"] * {{ color: #e8efe9; }}
section[data-testid="stSidebar"] [data-testid="stPageLink"] a {{ border-radius: 10px; padding: 0.45rem 0.8rem; }}
section[data-testid="stSidebar"] [data-testid="stPageLink"] a:hover {{ background: #1f3d2f; }}
.am-active {{ background: #2a4a3a; border-radius: 10px; padding: 0.55rem 0.8rem; margin: 0 0 0.25rem 0;
             font-weight: 600; display: flex; gap: .6rem; align-items: center; }}
.am-badge {{ background: #e0402b; color: #fff !important; border-radius: 999px; padding: 0 .45rem;
            font-size: .75rem; margin-left: auto; }}

/* logo */
.am-logo {{ display: flex; align-items: center; gap: .55rem; margin: .2rem 0 1.4rem 0; }}
.am-logo .flame {{ font-size: 2rem; line-height: 1; }}
.am-logo b {{ font-size: 1.35rem; display: block; line-height: 1.1; }}
.am-logo small {{ font-size: .8rem; opacity: .85; }}

/* the person signed in, bottom of the sidebar */
.am-user {{ display: flex; gap: .6rem; align-items: center; margin-top: 2rem; }}
.am-avatar {{ width: 40px; height: 40px; border-radius: 50%; background: #e4641c; color: #fff !important;
             display: flex; align-items: center; justify-content: center; font-weight: 700; }}
.am-user small {{ display: block; opacity: .75; font-size: .78rem; }}

.st-key-card_signin {{ max-width: 640px; }}

/* white cards */
[class*="st-key-card"] {{ background: #fff; border: 1px solid #e8e6df; border-radius: 16px;
                          padding: 1.1rem 1.2rem; box-shadow: 0 1px 3px rgba(0,0,0,.04); }}
.am-card-title {{ font-weight: 600; font-size: 1.05rem; margin-bottom: .4rem; }}
.am-muted {{ color: #6b6f6a; font-size: .85rem; }}
.am-big {{ font-size: 2.2rem; font-weight: 500; line-height: 1.1; }}

/* the alert card: dark green on computers, orange on phones (as in the design) */
.st-key-alertcard {{ background: {GREEN}; border-radius: 16px; padding: 1.3rem 1.4rem; color: #fff; }}
.st-key-alertcard * {{ color: #fff; }}
.st-key-alertcard h3 {{ margin: 0 0 .6rem 0; font-size: 1.3rem; }}
.st-key-alertcard [data-testid="stPageLink"] a {{ background: #fff; border-radius: 8px; padding: .35rem .9rem;
                                                 display: inline-flex; }}
.st-key-alertcard [data-testid="stPageLink"] a * {{ color: {GREEN} !important; font-weight: 600; }}

/* legend */
.am-legend span {{ display: inline-flex; align-items: center; gap: .35rem; margin: .15rem .9rem .15rem 0; }}
.am-legend i {{ width: 14px; height: 14px; border-radius: 3px; display: inline-block; }}

/* list of alerts */
.am-row {{ display: flex; justify-content: space-between; align-items: center; padding: .55rem 0;
          border-bottom: 1px solid #efede7; font-size: .9rem; }}
.am-row:last-child {{ border-bottom: none; }}
.am-pill {{ border-radius: 6px; padding: .05rem .5rem; font-size: .75rem; font-weight: 600; }}

/* phone bar at the bottom: hidden on computers */
.st-key-bottomnav {{ display: none; }}
.am-phone-only {{ display: none; }}

@media (max-width: 700px) {{
  section[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"],
  [data-testid="stExpandSidebarButton"] {{ display: none !important; }}
  .block-container {{ padding: .8rem .8rem 6rem .8rem; }}
  .am-phone-only {{ display: block; }}
  .am-computer-only {{ display: none; }}
  .st-key-alertcard {{ background: {ORANGE}; }}
  .st-key-card_legend {{ display: none; }}  /* the map card has its own legend */
  .st-key-alertcard [data-testid="stPageLink"] a * {{ color: {ORANGE} !important; }}
  .st-key-bottomnav {{ display: flex; flex-direction: row; justify-content: space-around; gap: 0;
                       position: fixed; left: 0; right: 0; bottom: 0; z-index: 1000;
                       background: {GREEN}; padding: .35rem .3rem .6rem .3rem; }}
  .st-key-bottomnav > div {{ width: auto !important; flex: 1 1 0; min-width: 0; }}
  .st-key-bottomnav a {{ flex-direction: column; text-align: center; padding: .2rem 0 !important; }}
  .st-key-bottomnav a * {{ color: #e8efe9 !important; font-size: .75rem !important; }}
}}
</style>
"""


def apply_style() -> None:
    st.html(CSS)


def notice() -> None:
    """The required test notice. Always the first thing on every page."""
    st.error(f"**{logic.NOTICE}**", icon="⚠️")


def logo(where) -> None:
    where.markdown(
        "<div class='am-logo'><span class='flame'>🔥</span>"
        "<div><b>AlertMe</b><small>Veld Fire Alerts</small></div></div>",
        unsafe_allow_html=True,
    )


# --- which week is shown ----------------------------------------------------------------------

def week_choice() -> str:
    """'latest' or 'example'. Kept in session_state so it stays the same on every page."""
    return st.session_state.get("week_choice", "latest")


def week_switch(info: dict) -> None:
    def changed():
        # clicking the week already chosen un-selects it; keep the old week then
        st.session_state.week_choice = st.session_state._week_widget or week_choice()

    st.session_state._week_widget = week_choice()
    st.segmented_control(
        "Week shown", ["latest", "example"], key="_week_widget", on_change=changed,
        format_func=lambda w: "This week" if w == "latest" else "Fire-season example",
        label_visibility="collapsed",
    )


def example_banner(info: dict) -> None:
    if week_choice() == "example":
        example = info["example"]
        st.warning(f"**{example['label']}** ({logic.nice_week(example['week_start'], example['week_end'])}). "
                   "A past week, shown so you can see the map when many fires are expected. "
                   "It is not this week's forecast.", icon="📅")


def header(title: str, subtitle: str, info: dict) -> None:
    """Page title on the left, data date and week switch on the right."""
    phone_logo()
    left, right = st.columns([3, 2], vertical_alignment="bottom")
    left.markdown(f"## {title}")
    left.caption(subtitle)
    with right:
        st.caption(f"Data updated: {logic.nice_date(info['generated'])}")
        week_switch(info)
    example_banner(info)


# --- menus ------------------------------------------------------------------------------------

def sidebar(current: str | None, tester: dict | None, alert_count: int) -> None:
    with st.sidebar:
        logo(st)
        if current is None:  # not signed in yet: logo only
            return
        for file, label, _shona, icon in NAV:
            badge = f"<span class='am-badge'>{alert_count}</span>" if file == "page_alerts.py" and alert_count else ""
            if file == current:
                st.markdown(f"<div class='am-active'>{html.escape(label)}{badge}</div>", unsafe_allow_html=True)
            else:
                st.page_link(file, label=label + (f"  ({alert_count})" if badge else ""), icon=icon)
        if tester:
            initials = "".join(part[0] for part in tester["first_name"].split()[:2]).upper()
            st.markdown(
                f"<div class='am-user'><div class='am-avatar'>{html.escape(initials)}</div><div>"
                f"<b>{html.escape(tester['first_name'])}</b>"
                f"<small>{html.escape(tester['role'])}, {html.escape(tester['district'])}</small></div></div>",
                unsafe_allow_html=True,
            )


def bottom_nav(current: str) -> None:
    """The 5-button bar at the bottom of phone screens (hidden on computers by the CSS)."""
    with st.container(key="bottomnav"):
        for file, _label, shona, icon in NAV:
            if shona:
                st.page_link(file, label=shona, icon=icon)


def phone_logo() -> None:
    st.markdown(
        "<div class='am-phone-only'><div class='am-logo'><span class='flame'>🔥</span>"
        "<div><b>AlertMe</b><small>Veld Fire Alerts</small></div></div></div>",
        unsafe_allow_html=True,
    )


# --- cards ------------------------------------------------------------------------------------

def card(key: str):
    """A white rounded card: `with card("x"): ...`."""
    return st.container(key=f"card_{key}")


def card_title(text: str, note: str = "") -> None:
    extra = f" <span class='am-muted'>{html.escape(note)}</span>" if note else ""
    st.markdown(f"<div class='am-card-title'>{html.escape(text)}{extra}</div>", unsafe_allow_html=True)


def legend() -> None:
    st.markdown(
        "<div class='am-legend'>" + "".join(
            f"<span><i style='background:{logic.RISK_HEX[level]}'></i>{logic.RISK_LABELS[level]}</span>"
            for level in logic.RISK_ORDER) + "</div>",
        unsafe_allow_html=True,
    )


def pill(level: str) -> str:
    colour = logic.RISK_HEX[level]
    return (f"<span class='am-pill' style='color:{colour};background:{colour}1f'>"
            f"{logic.RISK_LABELS[level]}</span>")


# --- maps -------------------------------------------------------------------------------------

VIEW = pdk.ViewState(latitude=-19.0, longitude=29.8, zoom=4.85)  # whole country fits a phone screen
CITY_LAYER = pdk.Layer(
    "TextLayer", logic.CITIES, get_position=["lon", "lat"], get_text="name", get_size=13,
    get_color=[25, 25, 25], get_text_anchor="'middle'", font_weight=700,
    font_family="'Helvetica, Arial, sans-serif'",  # inner quotes: pydeck reads plain text as a formula
    outline_width=3, outline_color=[255, 255, 255], font_settings={"sdf": True},
)


def district_map(forecast, height: int = 470) -> None:
    layer = pdk.Layer("GeoJsonLayer", logic.district_map(forecast), get_fill_color="properties.colour",
                      get_line_color=[255, 255, 255, 160], line_width_min_pixels=0.6, pickable=True)
    st.pydeck_chart(
        pdk.Deck(layers=[layer, CITY_LAYER], initial_view_state=VIEW, map_style=None,
                 tooltip={"html": "<b>{district}</b><br/>Risk: <b>{level}</b><br/>{detail}"}),
        height=height, width="stretch",
    )


def square_map(forecast, height: int = 470) -> None:
    layer = pdk.Layer("PolygonLayer", logic.square_polygons(forecast), get_polygon="polygon",
                      get_fill_color="colour", stroked=False, pickable=True)
    st.pydeck_chart(
        pdk.Deck(layers=[layer, CITY_LAYER], initial_view_state=VIEW, map_style=None,
                 tooltip={"html": "<b>{district}</b>, {province}<br/>Risk: <b>{risk_label}</b>"}),
        height=height, width="stretch",
    )


# --- sign-in (name, role, district, consent; no password) -------------------------------------

def sign_in_form() -> None:
    salt = privacy_salt()
    if salt is None:
        st.error("The app isn't fully set up (privacy salt missing in secrets). Please contact the team.")
        return

    districts = logic.load_districts()
    provinces = dict(zip(districts["district"], districts["province"]))

    phone_logo()
    st.markdown("## Welcome to AlertMe")
    st.caption("Weekly veld fire risk for Zimbabwe, from NASA satellite and weather data. "
               "Please sign in to test it.")
    with st.container(key="card_signin"):
        with st.form("sign_in", border=False):
            name = st.text_input("Your name", max_chars=logic.MAX_NAME)
            role = st.selectbox("Your role", logic.ROLES, index=None, placeholder="Choose your role")
            district = st.selectbox("Your district", districts["district"].tolist(), index=None,
                                    placeholder="Choose your district",
                                    format_func=lambda d: f"{d} ({provinces[d]})")
            st.markdown(
                "**What we collect and why:** your name, role and district, which pages you open, and your "
                "feedback. We use it only to improve this test of AlertMe. Your name is never shown in "
                "reports or downloads. You can ask us to delete your data at any time: [CONTACT DETAILS]."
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
