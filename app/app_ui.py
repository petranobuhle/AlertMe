"""The look of the website: colours, cards, sidebar, phone menu, banner, sign-in, maps.

Every public page uses these, so they all look the same. The pages themselves (page_*.py)
only decide *what* to show.

Pictures: the sunset banner is a small drawing made in code below (SVG, under 3 KB), so we own it
and it loads fast on slow phones. No photos are used.
"""

import html
from datetime import datetime
from urllib.parse import quote
from zoneinfo import ZoneInfo

import pydeck as pdk
import streamlit as st

import app_logic as logic
from app_common import privacy_salt, save

INK = "#1b1615"  # near-black sidebar
RED = "#9b1c1c"  # buttons, active menu item, phone header
RED_SOFT = "#fbecea"  # Shona alert card background
PAGE = "#f3f1ee"

# Pages in the menu: (file, label in the sidebar, label in the phone menu or None, icon)
NAV = [
    ("page_overview.py", "Dashboard", "Home", ":material/home:"),
    ("page_map.py", "Risk Map", "Map", ":material/map:"),
    ("page_alerts.py", "Alerts", "Alerts", ":material/notifications:"),
    ("page_weather.py", "Weather", None, ":material/partly_cloudy_day:"),
    ("page_fires.py", "Satellite Fires", None, ":material/local_fire_department:"),
    ("page_feedback.py", "Feedback", None, ":material/rate_review:"),
    ("page_more.py", "About", "More", ":material/menu:"),
]

# Sunset over hills with acacia trees, drawn in code (our own drawing, no licence needed).
_ACACIA = ("<g fill='#1d1210'><path d='M{x} 300 l4-96 h5 l4 96z'/>"
           "<ellipse cx='{cx}' cy='{cy}' rx='{rx}' ry='11'/><ellipse cx='{cx2}' cy='{cy2}' rx='{rx2}' ry='8'/></g>")
BANNER_SVG = (
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1200 300' preserveAspectRatio='xMidYMid slice'>"
    "<defs><linearGradient id='s' x1='0' y1='0' x2='0' y2='1'>"
    "<stop offset='0' stop-color='#3a2135'/><stop offset='.45' stop-color='#a8402c'/>"
    "<stop offset='.8' stop-color='#ec9a45'/><stop offset='1' stop-color='#f6c26b'/></linearGradient>"
    "<linearGradient id='d' x1='0' y1='0' x2='1' y2='0'>"
    "<stop offset='0' stop-color='#000' stop-opacity='.55'/><stop offset='.6' stop-color='#000' stop-opacity='0'/>"
    "</linearGradient></defs>"
    "<rect width='1200' height='300' fill='url(#s)'/>"
    "<circle cx='860' cy='205' r='46' fill='#ffd88a' opacity='.9'/>"
    "<path d='M0 225 Q160 170 330 210 T700 200 T1200 190 V300 H0z' fill='#5a2a22' opacity='.75'/>"
    "<path d='M0 255 Q220 225 480 250 T1200 240 V300 H0z' fill='#2b1714'/>"
    + _ACACIA.format(x=700, cx=707, cy=204, rx=50, cx2=690, cy2=193, rx2=28)
    + _ACACIA.format(x=1010, cx=1017, cy=198, rx=60, cx2=1038, cy2=187, rx2=32)
    + _ACACIA.format(x=140, cx=147, cy=210, rx=38, cx2=162, cy2=200, rx2=22)
    + "<rect width='1200' height='300' fill='url(#d)'/></svg>"
)
BANNER_URL = "data:image/svg+xml;utf8," + quote(BANNER_SVG)

CSS = f"""
<style>
/* page background and width */
.stApp {{ background: {PAGE}; }}
.block-container {{ padding-top: 1.2rem; max-width: 1220px; }}
header[data-testid="stHeader"] {{ background: transparent; }}

/* buttons: dark red */
.stButton button[kind="primary"], [data-testid="stFormSubmitButton"] button {{
  background: {RED}; border-color: {RED}; color: #fff; border-radius: 10px; }}

/* near-black sidebar */
section[data-testid="stSidebar"] {{ background: {INK}; }}
section[data-testid="stSidebar"] * {{ color: #f1ecea; }}
section[data-testid="stSidebar"] [data-testid="stPageLink"] a {{ border-radius: 10px; padding: 0.5rem 0.8rem; }}
section[data-testid="stSidebar"] [data-testid="stPageLink"] a:hover {{ background: #2c2422; }}
.am-active {{ background: {RED}; border-radius: 10px; padding: 0.6rem 0.9rem; margin: 0 0 0.25rem 0;
             font-weight: 600; display: flex; gap: .6rem; align-items: center; }}
.am-badge {{ background: #e0402b; color: #fff !important; border-radius: 999px; padding: 0 .45rem;
            font-size: .75rem; margin-left: auto; }}

/* "protect your farm" box in the sidebar */
.st-key-protect {{ background: linear-gradient(160deg, #4a1d18, {RED}); border-radius: 14px;
                   padding: 1rem 1rem .6rem 1rem; margin-top: 1.6rem; }}
.st-key-protect b {{ font-size: 1.25rem; line-height: 1.2; display: block; }}
.st-key-protect [data-testid="stPageLink"] a {{ background: #fff; border-radius: 8px; display: inline-flex; }}
.st-key-protect [data-testid="stPageLink"] a * {{ color: {INK} !important; font-weight: 600; }}

/* logo */
.am-logo {{ display: flex; align-items: center; gap: .55rem; margin: .2rem 0 1.4rem 0; }}
.am-logo .flame {{ font-size: 2rem; line-height: 1; }}
.am-logo b {{ font-size: 1.45rem; display: block; line-height: 1.1; }}
.am-logo small {{ font-size: .75rem; opacity: .85; }}

/* the person signed in, bottom of the sidebar */
.am-user {{ display: flex; gap: .6rem; align-items: center; margin-top: 1.4rem; }}
.am-avatar {{ width: 38px; height: 38px; border-radius: 50%; background: {RED}; color: #fff !important;
             display: inline-flex; align-items: center; justify-content: center; font-weight: 700; }}
.am-user small {{ display: block; opacity: .75; font-size: .78rem; }}

.st-key-card_signin {{ max-width: 640px; }}

/* sunset banner with greeting and district search */
.st-key-banner {{ background: #6b2a20 url("{BANNER_URL}") center / cover no-repeat; border-radius: 18px;
                  padding: 1.4rem 1.6rem 1.1rem 1.6rem; color: #fff; }}
.st-key-banner * {{ color: #fff; }}
.st-key-banner h1 {{ font-size: 1.9rem; margin: 0; padding: 0; }}
.st-key-banner [data-testid="stSelectbox"] {{ max-width: 460px; }}
.st-key-banner [data-baseweb="select"] > div {{ background: rgba(255,255,255,.95); border-radius: 10px; }}
.st-key-banner [data-baseweb="select"] * {{ color: #222 !important; }}
.am-top {{ display: flex; justify-content: flex-end; gap: .6rem; align-items: center; }}
.am-bell {{ background: rgba(255,255,255,.18); border-radius: 999px; padding: .25rem .7rem; font-size: .9rem; }}
.am-found {{ background: rgba(255,255,255,.95); color: #222 !important; border-radius: 10px; padding: .35rem .7rem;
            display: inline-block; font-size: .9rem; }}
.am-found * {{ color: #222 !important; }}

/* white cards */
[class*="st-key-card"] {{ background: #fff; border: 1px solid #e9e5e1; border-radius: 16px;
                          padding: 1.1rem 1.2rem; box-shadow: 0 1px 3px rgba(0,0,0,.05); }}
.am-card-title {{ font-weight: 650; font-size: 1.1rem; margin-bottom: .3rem; }}
.am-muted {{ color: #6f6a67; font-size: .85rem; }}
.am-big {{ font-size: 2rem; font-weight: 600; line-height: 1.1; }}

/* the 4 number cards: one row on computers, 2 x 2 on phones */
.am-stats {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: .8rem; margin: .2rem 0 .4rem 0; }}
.am-stat {{ background: #fff; border: 1px solid #e9e5e1; border-radius: 16px; padding: .9rem 1rem;
           display: flex; gap: .75rem; align-items: center; }}
.am-stat .icon {{ width: 44px; height: 44px; border-radius: 50%; display: flex; align-items: center;
                 justify-content: center; font-size: 1.3rem; flex-shrink: 0; }}
.am-stat .label {{ font-size: .82rem; color: #3d3836; font-weight: 600; }}
.am-stat .num {{ font-size: 1.7rem; font-weight: 650; line-height: 1.15; }}
.am-stat .chg {{ font-size: .76rem; color: #6f6a67; }}

/* weather numbers in one row */
.am-weather {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: .5rem; margin: .4rem 0; }}
.am-weather b {{ font-size: 1.35rem; display: block; }}
.am-weather small {{ color: #6f6a67; }}

/* red Shona alert card */
.st-key-alertcard {{ background: {RED_SOFT}; border: 1px solid #f2cfca; border-radius: 16px; padding: 1.2rem 1.3rem; }}
.st-key-alertcard h3 {{ color: {RED}; margin: 0 0 .5rem 0; font-size: 1.3rem; }}
.st-key-alertcard [data-testid="stPageLink"] a {{ background: {RED}; border-radius: 10px; padding: .45rem 1rem;
                                                 display: inline-flex; }}
.st-key-alertcard [data-testid="stPageLink"] a * {{ color: #fff !important; font-weight: 600; }}

/* legend: colour + words, always together */
.am-legend span {{ display: inline-flex; align-items: center; gap: .4rem; margin: .15rem 1rem .15rem 0;
                  font-size: .88rem; }}
.am-legend i {{ width: 14px; height: 14px; border-radius: 50%; display: inline-block; flex-shrink: 0; }}

/* lists */
.am-row {{ display: flex; justify-content: space-between; align-items: center; padding: .55rem 0;
          border-bottom: 1px solid #f0ebe7; font-size: .9rem; }}
.am-row:last-child {{ border-bottom: none; }}
.am-pill {{ border-radius: 6px; padding: .05rem .5rem; font-size: .75rem; font-weight: 600; }}

/* phone-only parts: hidden on computers */
.st-key-bottomnav, .st-key-phonetiles {{ display: none; }}
.am-phone-only {{ display: none; }}

@media (max-width: 700px) {{
  section[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"],
  [data-testid="stExpandSidebarButton"] {{ display: none !important; }}
  .block-container {{ padding: .8rem .8rem 6rem .8rem; }}
  .am-phone-only {{ display: block; }}
  .am-computer-only {{ display: none !important; }}
  .am-phone-bar {{ background: {RED}; color: #fff; border-radius: 14px; padding: .55rem .9rem;
                  display: flex; justify-content: space-between; align-items: center; }}
  .am-phone-bar * {{ color: #fff !important; }}
  .am-phone-bar .am-logo {{ margin: 0; }}
  .st-key-banner {{ padding: 1.1rem 1rem .9rem 1rem; }}
  .st-key-banner h1 {{ font-size: 1.5rem; }}
  .am-stats {{ grid-template-columns: 1fr 1fr; gap: .55rem; }}
  .am-stat {{ padding: .7rem; gap: .5rem; }}
  .am-stat .icon {{ width: 36px; height: 36px; font-size: 1.05rem; }}
  .am-stat .num {{ font-size: 1.4rem; }}
  .st-key-phonetiles {{ display: grid; grid-template-columns: 1fr 1fr; gap: .55rem; }}
  .st-key-phonetiles > div {{ width: auto !important; }}
  .st-key-phonetiles a {{ background: #fff; border: 1px solid #e9e5e1; border-radius: 14px; padding: .9rem .4rem !important;
                          flex-direction: column; text-align: center; }}
  .st-key-phonetiles a * {{ color: {INK} !important; font-weight: 600; }}
  .st-key-phonetiles a [data-testid="stIconMaterial"] {{ color: {RED} !important; font-size: 1.6rem; }}
  .st-key-bottomnav {{ display: flex; flex-direction: row; justify-content: space-around; gap: 0;
                       position: fixed; left: 0; right: 0; bottom: 0; z-index: 1000;
                       background: #fff; border-top: 1px solid #e9e5e1; padding: .35rem .3rem .6rem .3rem; }}
  .st-key-bottomnav > div {{ width: auto !important; flex: 1 1 0; min-width: 0; }}
  .st-key-bottomnav a {{ flex-direction: column; text-align: center; padding: .2rem 0 !important; }}
  .st-key-bottomnav a * {{ color: #4a4442 !important; font-size: .75rem !important; }}
}}
</style>
"""


def apply_style() -> None:
    st.html(CSS)


def notice() -> None:
    """The required test notice. Always the first thing on every page."""
    st.error(f"**{logic.NOTICE}**", icon="⚠️")


LOGO_HTML = ("<div class='am-logo'><span class='flame'>🔥</span>"
             "<div><b>AlertMe</b><small>Zimbabwe Veld Fire Risk</small></div></div>")


def logo(where) -> None:
    where.markdown(LOGO_HTML, unsafe_allow_html=True)


def initials(tester: dict) -> str:
    return "".join(part[0] for part in tester["first_name"].split()[:2]).upper()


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


def week_row(info: dict) -> None:
    """Week switch and data date, then the example label if the example is shown."""
    left, right = st.columns([3, 2], vertical_alignment="center")
    with left:
        week_switch(info)
    right.caption(f"Data updated: {logic.nice_date(info['generated'])}")
    example_banner(info)


def header(title: str, subtitle: str, info: dict) -> None:
    """Title for the inner pages (the Dashboard page has the sunset banner instead)."""
    phone_bar()
    st.markdown(f"## {title}")
    st.caption(subtitle)
    week_row(info)


# --- menus ------------------------------------------------------------------------------------

def sidebar(current: str | None, tester: dict | None, alert_count: int) -> None:
    with st.sidebar:
        logo(st)
        if current is None:  # not signed in yet: logo only
            return
        for file, label, _phone, icon in NAV:
            badge = f"<span class='am-badge'>{alert_count}</span>" if file == "page_alerts.py" and alert_count else ""
            if file == current:
                st.markdown(f"<div class='am-active'>{html.escape(label)}{badge}</div>", unsafe_allow_html=True)
            else:
                st.page_link(file, label=label + (f"  ({alert_count})" if badge else ""), icon=icon)
        with st.container(key="protect"):
            st.markdown("<b>Protect your farm and community</b>", unsafe_allow_html=True)
            st.page_link("page_alerts.py", label="Fire safety tips", icon=":material/arrow_forward:")
        if tester:
            st.markdown(
                f"<div class='am-user'><div class='am-avatar'>{html.escape(initials(tester))}</div><div>"
                f"<b>{html.escape(tester['first_name'])}</b>"
                f"<small>{html.escape(tester['role'])}, {html.escape(tester['district'])}</small></div></div>",
                unsafe_allow_html=True,
            )


def bottom_nav(current: str) -> None:
    """The menu at the bottom of phone screens (hidden on computers by the CSS)."""
    with st.container(key="bottomnav"):
        for file, _label, phone, icon in NAV:
            if phone:
                st.page_link(file, label=phone, icon=icon)


def phone_bar() -> None:
    """Red AlertMe bar at the top of phone screens."""
    st.markdown(f"<div class='am-phone-only'><div class='am-phone-bar'>{LOGO_HTML}<span>🔔</span></div></div>",
                unsafe_allow_html=True)


def phone_logo() -> None:  # kept for the sign-in screen
    phone_bar()


def phone_tiles() -> None:
    """2 x 2 shortcut tiles on phones, as in the design (hidden on computers)."""
    with st.container(key="phonetiles"):
        st.page_link("page_map.py", label="Risk Map", icon=":material/map:")
        st.page_link("page_weather.py", label="Weather", icon=":material/partly_cloudy_day:")
        st.page_link("page_fires.py", label="Satellite Fires", icon=":material/local_fire_department:")
        st.page_link("page_alerts.py", label="Fire Safety Tips", icon=":material/menu_book:")


# --- the Dashboard banner -----------------------------------------------------------------------

def greeting_part() -> str:
    return logic.part_of_day(datetime.now(ZoneInfo(logic.LOCAL_TZ)).hour)


def banner(tester: dict, forecast, alert: dict, alert_count: int) -> None:
    """Sunset banner: bell and initials, greeting, district search with its risk level."""
    part = greeting_part()
    shona = alert.get("greeting", {})
    name = html.escape(tester["first_name"])
    with st.container(key="banner"):
        st.markdown(
            f"<div class='am-top am-computer-only'><span class='am-bell'>🔔 {alert_count} on alert</span>"
            f"<span class='am-avatar'>{html.escape(initials(tester))}</span></div>"
            f"<div class='am-computer-only'><h1>Good {part}, {name}</h1>"
            "<div>Here's the veld fire outlook for Zimbabwe</div></div>"
            f"<div class='am-phone-only'><h1>{html.escape(shona.get(part, ''))}</h1>"
            f"<div>{html.escape(shona.get('subtitle', ''))}</div></div>",
            unsafe_allow_html=True,
        )
        districts = logic.load_districts()["district"].tolist()
        found = st.selectbox("Search district", districts, index=None, placeholder="🔍 Search district…",
                             label_visibility="collapsed", key="district_search")
        if found:
            level = logic.district_level(forecast, found)
            st.markdown(f"<span class='am-found'><b>{html.escape(found)}</b>: {pill(level)} "
                        f"{html.escape(logic.RISK_WORDS[level])}</span>", unsafe_allow_html=True)


def stat_cards(forecast, info_week: dict) -> None:
    """High / Medium / Low districts and satellite fires, with the change from last week."""
    counts = logic.district_counts(forecast)
    previous = info_week.get("previous_week") or {}
    before = previous.get("districts", {})
    fires = logic.fires_last_week(forecast)["fires"]
    items = [
        ("🔥", "#fde3e0", "High risk districts", counts["high"], logic.change_text(counts["high"], before.get("high"))),
        ("🔥", "#fdebd7", "Medium risk districts", counts["medium"],
         logic.change_text(counts["medium"], before.get("medium"))),
        ("🌿", "#e5f0dc", "Low risk districts", counts["low"], logic.change_text(counts["low"], before.get("low"))),
        ("🛰️", "#ecebea", "Satellite fires (last week)", fires, logic.change_text(fires, previous.get("fires"))),
    ]
    st.markdown("<div class='am-stats'>" + "".join(
        f"<div class='am-stat'><div class='icon' style='background:{bg}'>{icon}</div><div>"
        f"<div class='label'>{label}</div><div class='num'>{num:,}</div><div class='chg'>{chg}</div></div></div>"
        for icon, bg, label, num, chg in items) + "</div>", unsafe_allow_html=True)


# --- cards ------------------------------------------------------------------------------------

def card(key: str):
    """A white rounded card: `with card("x"): ...`."""
    return st.container(key=f"card_{key}")


def card_title(text: str, note: str = "") -> None:
    extra = f" <span class='am-muted'>{html.escape(note)}</span>" if note else ""
    st.markdown(f"<div class='am-card-title'>{html.escape(text)}{extra}</div>", unsafe_allow_html=True)


def legend(vertical: bool = False) -> None:
    """Each colour with its words: High: fire very likely, Medium: be careful, Low risk: still follow the fire rules."""
    style = " style='display:flex;flex-direction:column'" if vertical else ""
    st.markdown(
        f"<div class='am-legend'{style}>" + "".join(
            f"<span><i style='background:{logic.RISK_HEX[level]}'></i>{html.escape(logic.RISK_WORDS[level])}</span>"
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
                 tooltip={"html": "<b>{district}</b><br/><b>{words}</b><br/>{detail}"}),
        height=height, width="stretch",
    )


def square_map(forecast, height: int = 470) -> None:
    squares = logic.square_polygons(forecast)
    squares["words"] = squares["risk"].map(logic.RISK_WORDS)
    layer = pdk.Layer("PolygonLayer", squares, get_polygon="polygon",
                      get_fill_color="colour", stroked=False, pickable=True)
    st.pydeck_chart(
        pdk.Deck(layers=[layer, CITY_LAYER], initial_view_state=VIEW, map_style=None,
                 tooltip={"html": "<b>{district}</b>, {province}<br/><b>{words}</b>"}),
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
