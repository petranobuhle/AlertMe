"""The look of the website: colours, cards, sidebar, phone menu, banner, sign-in, maps.

Every public page uses these, so they all look the same. The pages themselves (page_*.py)
only decide *what* to show.

Pictures: no photos yet, and no emojis. Icons are tiny line drawings made in code below (our own,
no licence needed, nothing to download on slow phones).
"""

import html
from datetime import datetime
from zoneinfo import ZoneInfo

import pydeck as pdk
import streamlit as st

import app_logic as logic
from app_common import privacy_salt, save

# --- design system: every colour the website uses ---------------------------------------------
FOREST = "#153B2D"  # menus, top banner, phone bar
GREEN_2 = "#286348"  # active menu item, sidebar box
PAGE = "#F4F2EA"  # warm off-white page background
INK = "#23262A"  # dark charcoal text
MUTED = "#5f625f"  # small grey text (readable on white and off-white)
LINE = "#e4e0d5"  # card borders
ORANGE = "#E78A32"  # highlights: logo flame, active-item marker
BUTTON = "#B3541E"  # burnt orange for buttons: darker than ORANGE so white text is readable
RED = logic.RISK_HEX["high"]  # deep red: high risk and the alert card
RED_SOFT = "#fbeae7"  # alert card background
RADIUS = "10px"

# Pages in the menu: (file, label in the sidebar, label in the phone menu or None, icon)
NAV = [
    ("page_overview.py", "Overview", "Home", ":material/home:"),
    ("page_map.py", "Risk Map", "Map", ":material/map:"),
    ("page_alerts.py", "Alerts", "Alerts", ":material/notifications:"),
    ("page_weather.py", "Weather", None, ":material/partly_cloudy_day:"),
    ("page_fires.py", "Fire Detections", None, ":material/local_fire_department:"),
    ("page_feedback.py", "Feedback", None, ":material/rate_review:"),
    ("page_more.py", "About", "More", ":material/menu:"),
]

# Line icons (24 x 24), drawn for AlertMe.
_ICON_PATHS = {
    "flame": "<path d='M12 3c.6 3.6 5 5.6 5 10.5a5 5 0 0 1-10 0c0-2.6 1.4-4 2.4-5.6.9 1.3 1.6 2.3 1.6 3.9"
             " 1.5-1.8 1.5-5 1-8.8z'/>",
    "warning": "<path d='M12 3.5 2.5 20h19z'/><path d='M12 10v4.5M12 17.2v.3'/>",
    "leaf": "<path d='M5 19c0-8.5 5.5-14 15-14 0 9-5.5 14-14.5 14'/><path d='M5 19l7.5-7.5'/>",
    "satellite": "<path d='M4 9.5a10.5 10.5 0 0 0 10.5 10.5z'/><path d='M9 15l4.5-4.5'/><circle cx='14.5' cy='9.5' r='1.3'/>"
                 "<path d='M16.5 4.5a3.5 3.5 0 0 1 3 3M16 1.8a6.5 6.5 0 0 1 6.2 6.2'/>",
    "bell": "<path d='M6 16v-5a6 6 0 0 1 12 0v5l1.5 2h-15z'/><path d='M10 20.5h4'/>",
    "sun": "<circle cx='12' cy='12' r='4'/><path d='M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4"
           "M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4'/>",
    "wind": "<path d='M3 9h11a3 3 0 1 0-3-3M3 13h15a3 3 0 1 1-3 3M3 17h7'/>",
    "drop": "<path d='M12 3s6 6.8 6 11a6 6 0 0 1-12 0c0-4.2 6-11 6-11z'/>",
    "rain": "<path d='M7 15a4 4 0 0 1 .5-8 5.5 5.5 0 0 1 10.5 1.5A3.3 3.3 0 0 1 17.5 15z'/>"
            "<path d='M9 18l-1 2.5M13 18l-1 2.5M17 18l-1 2.5'/>",
}


def icon(name: str, size: int = 20, colour: str = "currentColor") -> str:
    """One of our line icons as inline SVG (for use inside HTML)."""
    return (f"<svg class='am-icon' width='{size}' height='{size}' viewBox='0 0 24 24' fill='none' "
            f"stroke='{colour}' stroke-width='1.9' stroke-linecap='round' stroke-linejoin='round' "
            f"aria-hidden='true'>{_ICON_PATHS[name]}</svg>")


CSS = f"""
<style>
/* page background, width and type */
.stApp {{ background: {PAGE}; color: {INK}; }}
.block-container {{ padding-top: 1.2rem; max-width: 1240px; }}
header[data-testid="stHeader"] {{ background: transparent; }}
h1, h2, h3 {{ color: {INK}; font-weight: 700; letter-spacing: -0.01em; }}
.block-container h2 {{ font-size: 1.65rem; }}
.am-icon {{ vertical-align: -0.2em; flex-shrink: 0; }}

/* buttons: burnt orange */
.stButton button[kind="primary"], [data-testid="stFormSubmitButton"] button {{
  background: {BUTTON}; border-color: {BUTTON}; color: #fff; border-radius: 8px; font-weight: 600; }}
.stButton button[kind="primary"]:hover, [data-testid="stFormSubmitButton"] button:hover {{
  background: #9a4717; border-color: #9a4717; color: #fff; }}

/* deep forest-green sidebar */
section[data-testid="stSidebar"] {{ background: {FOREST}; }}
section[data-testid="stSidebar"] * {{ color: #eef2ee; }}
section[data-testid="stSidebar"] [data-testid="stPageLink"] a {{ border-radius: 8px; padding: 0.5rem 0.8rem; }}
section[data-testid="stSidebar"] [data-testid="stPageLink"] a:hover {{ background: rgba(255,255,255,.08); }}
.am-active {{ background: {GREEN_2}; border-left: 3px solid {ORANGE}; border-radius: 8px; padding: 0.55rem 0.9rem;
             margin: 0 0 0.25rem 0; font-weight: 600; display: flex; gap: .6rem; align-items: center; }}
.am-badge {{ background: {BUTTON}; color: #fff !important; border-radius: 999px; padding: 0 .45rem;
            font-size: .75rem; margin-left: auto; }}

/* "protect your farm" box in the sidebar */
.st-key-protect {{ background: {GREEN_2}; border-radius: {RADIUS}; padding: 1rem 1rem .6rem 1rem; margin-top: 1.6rem; }}
.st-key-protect b {{ font-size: 1.1rem; line-height: 1.25; display: block; }}
.st-key-protect [data-testid="stPageLink"] a {{ background: #fff; border-radius: 8px; display: inline-flex; }}
.st-key-protect [data-testid="stPageLink"] a * {{ color: {FOREST} !important; font-weight: 600; }}

/* logo */
.am-logo {{ display: flex; align-items: center; gap: .55rem; margin: .2rem 0 1.4rem 0; }}
.am-logo b {{ font-size: 1.4rem; display: block; line-height: 1.1; letter-spacing: -0.01em; }}
.am-logo small {{ font-size: .75rem; opacity: .85; }}

/* the person signed in, bottom of the sidebar */
.am-user {{ display: flex; gap: .6rem; align-items: center; margin-top: 1.4rem; }}
.am-avatar {{ width: 38px; height: 38px; border-radius: 50%; background: {BUTTON}; color: #fff !important;
             display: inline-flex; align-items: center; justify-content: center; font-weight: 700; }}
.am-user small {{ display: block; opacity: .8; font-size: .78rem; }}

.st-key-card_signin {{ max-width: 640px; }}

/* forest-green top banner with greeting and district search */
.st-key-banner {{ background: {FOREST}; border-radius: {RADIUS}; padding: 1.4rem 1.6rem 1.1rem 1.6rem; color: #fff; }}
.st-key-banner * {{ color: #fff; }}
.st-key-banner h1 {{ font-size: 1.8rem; margin: 0; padding: 0; color: #fff; }}
.st-key-banner [data-testid="stSelectbox"] {{ max-width: 460px; }}
.st-key-banner [data-baseweb="select"] > div {{ background: #fff; border-radius: 8px; }}
.st-key-banner [data-baseweb="select"] * {{ color: {INK} !important; }}
.am-top {{ display: flex; justify-content: flex-end; gap: .6rem; align-items: center; }}
.am-bell {{ background: rgba(255,255,255,.12); border-radius: 999px; padding: .25rem .7rem; font-size: .9rem;
           display: inline-flex; gap: .35rem; align-items: center; }}
.am-found {{ background: #fff; color: {INK} !important; border-radius: 8px; padding: .35rem .7rem;
            display: inline-block; font-size: .9rem; }}
.am-found b, .am-found span:not(.am-pill) {{ color: {INK} !important; }}

/* white cards */
[class*="st-key-card"] {{ background: #fff; border: 1px solid {LINE}; border-radius: {RADIUS};
                          padding: 1.1rem 1.2rem; box-shadow: 0 1px 2px rgba(21,59,45,.04); }}
.am-card-title {{ font-weight: 700; font-size: 1.05rem; margin-bottom: .3rem; color: {INK}; }}
.am-muted {{ color: {MUTED}; font-size: .85rem; }}
.am-big {{ font-size: 2rem; font-weight: 700; line-height: 1.1; }}

/* the 4 number cards: one row on computers, 2 x 2 on phones */
.am-stats {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: .8rem; margin: .2rem 0 .4rem 0; }}
.am-stat {{ background: #fff; border: 1px solid {LINE}; border-radius: {RADIUS}; padding: .9rem 1rem;
           display: flex; gap: .75rem; align-items: center; }}
.am-stat .icon {{ width: 44px; height: 44px; border-radius: 50%; display: flex; align-items: center;
                 justify-content: center; flex-shrink: 0; }}
.am-stat .label {{ font-size: .82rem; color: {INK}; font-weight: 600; }}
.am-stat .num {{ font-size: 1.7rem; font-weight: 700; line-height: 1.15; }}
.am-stat .chg {{ font-size: .76rem; color: {MUTED}; }}

/* weather numbers in one row */
.am-weather {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: .5rem; margin: .4rem 0; }}
.am-weather b {{ font-size: 1.35rem; display: flex; gap: .35rem; align-items: center; white-space: nowrap; }}
.am-weather small {{ color: {MUTED}; }}

/* red Shona alert card */
.st-key-alertcard {{ background: {RED_SOFT}; border: 1px solid #f0c8c2; border-left: 4px solid {RED};
                     border-radius: {RADIUS}; padding: 1.2rem 1.3rem; }}
.st-key-alertcard h3 {{ color: {RED}; margin: 0 0 .5rem 0; font-size: 1.25rem; display: flex; gap: .45rem;
                        align-items: center; }}
.st-key-alertcard [data-testid="stPageLink"] a {{ background: {RED}; border-radius: 8px; padding: .45rem 1rem;
                                                 display: inline-flex; }}
.st-key-alertcard [data-testid="stPageLink"] a * {{ color: #fff !important; font-weight: 600; }}

/* legend: colour + words, always together */
.am-legend span {{ display: inline-flex; align-items: center; gap: .4rem; margin: .15rem 1rem .15rem 0;
                  font-size: .88rem; }}
.am-legend i {{ width: 14px; height: 14px; border-radius: 3px; display: inline-block; flex-shrink: 0; }}

/* lists */
.am-row {{ display: flex; justify-content: space-between; align-items: center; padding: .55rem 0;
          border-bottom: 1px solid #efece4; font-size: .9rem; }}
.am-row:last-child {{ border-bottom: none; }}
.am-pill {{ border-radius: 5px; padding: .05rem .5rem; font-size: .75rem; font-weight: 700; }}

/* phone-only parts: hidden on computers */
.st-key-bottomnav, .st-key-phonetiles {{ display: none; }}
.am-phone-only {{ display: none; }}

@media (max-width: 700px) {{
  section[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"],
  [data-testid="stExpandSidebarButton"] {{ display: none !important; }}
  .block-container {{ padding: .8rem .8rem 6rem .8rem; }}
  .am-phone-only {{ display: block; }}
  .am-computer-only {{ display: none !important; }}
  .am-phone-bar {{ background: {FOREST}; color: #fff; border-radius: {RADIUS}; padding: .55rem .9rem;
                  display: flex; justify-content: space-between; align-items: center; }}
  .am-phone-bar * {{ color: #fff !important; }}
  .am-phone-bar .am-logo {{ margin: 0; }}
  .st-key-banner {{ padding: 1.1rem 1rem .9rem 1rem; }}
  .st-key-banner h1 {{ font-size: 1.45rem; }}
  .am-stats {{ grid-template-columns: 1fr 1fr; gap: .55rem; }}
  .am-stat {{ padding: .7rem; gap: .5rem; }}
  .am-stat .icon {{ width: 36px; height: 36px; }}
  .am-stat .num {{ font-size: 1.4rem; }}
  .am-weather b {{ font-size: 1.1rem; gap: .25rem; }}
  .st-key-phonetiles {{ display: grid; grid-template-columns: 1fr 1fr; gap: .55rem; }}
  .st-key-phonetiles > div {{ width: auto !important; }}
  .st-key-phonetiles a {{ background: #fff; border: 1px solid {LINE}; border-radius: {RADIUS}; padding: .9rem .4rem !important;
                          flex-direction: column; text-align: center; }}
  .st-key-phonetiles a * {{ color: {INK} !important; font-weight: 600; }}
  .st-key-phonetiles a [data-testid="stIconMaterial"] {{ color: {BUTTON} !important; font-size: 1.6rem; }}
  .st-key-bottomnav {{ display: flex; flex-direction: row; justify-content: space-around; gap: 0;
                       position: fixed; left: 0; right: 0; bottom: 0; z-index: 1000;
                       background: #fff; border-top: 1px solid {LINE}; padding: .35rem .3rem .6rem .3rem; }}
  .st-key-bottomnav > div {{ width: auto !important; flex: 1 1 0; min-width: 0; }}
  .st-key-bottomnav a {{ flex-direction: column; text-align: center; padding: .2rem 0 !important; }}
  .st-key-bottomnav a * {{ color: {INK} !important; font-size: .75rem !important; }}
  .st-key-bottomnav a [data-testid="stIconMaterial"] {{ color: {FOREST} !important; }}
}}
</style>
"""


def apply_style() -> None:
    st.html(CSS)


def notice() -> None:
    """The required test notice. Always the first thing on every page."""
    st.error(f"**{logic.NOTICE}**", icon=":material/warning:")


LOGO_HTML = (f"<div class='am-logo'>{icon('flame', 30, ORANGE)}"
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
                   "It is not this week's forecast.", icon=":material/calendar_month:")


def week_row(info: dict) -> None:
    """Week switch and data date, then the example label if the example is shown."""
    left, right = st.columns([3, 2], vertical_alignment="center")
    with left:
        week_switch(info)
    right.caption(f"Data updated: {logic.nice_date(info['generated'])}")
    example_banner(info)


def header(title: str, subtitle: str, info: dict) -> None:
    """Title for the inner pages (the Overview page has the green banner instead)."""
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
    """Green AlertMe bar at the top of phone screens."""
    st.markdown(f"<div class='am-phone-only'><div class='am-phone-bar'>{LOGO_HTML}{icon('bell', 22)}</div></div>",
                unsafe_allow_html=True)


def phone_logo() -> None:  # kept for the sign-in screen
    phone_bar()


def phone_tiles() -> None:
    """2 x 2 shortcut tiles on phones, as in the design (hidden on computers)."""
    with st.container(key="phonetiles"):
        st.page_link("page_map.py", label="Risk Map", icon=":material/map:")
        st.page_link("page_weather.py", label="Weather", icon=":material/partly_cloudy_day:")
        st.page_link("page_fires.py", label="Fire Detections", icon=":material/local_fire_department:")
        st.page_link("page_alerts.py", label="Fire Safety Tips", icon=":material/menu_book:")


# --- the Overview banner ------------------------------------------------------------------------

def greeting_part() -> str:
    return logic.part_of_day(datetime.now(ZoneInfo(logic.LOCAL_TZ)).hour)


def banner(tester: dict, forecast, alert: dict, alert_count: int) -> None:
    """Green banner: bell and initials, greeting, district search with its risk level."""
    part = greeting_part()
    shona = alert.get("greeting", {})
    name = html.escape(tester["first_name"])
    with st.container(key="banner"):
        st.markdown(
            f"<div class='am-top am-computer-only'><span class='am-bell'>{icon('bell', 16)} {alert_count} on alert</span>"
            f"<span class='am-avatar'>{html.escape(initials(tester))}</span></div>"
            f"<div class='am-computer-only'><h1>Good {part}, {name}</h1>"
            "<div>Here's the veld fire outlook for Zimbabwe</div></div>"
            f"<div class='am-phone-only'><h1>{html.escape(shona.get(part, ''))}</h1>"
            f"<div>{html.escape(shona.get('subtitle', ''))}</div></div>",
            unsafe_allow_html=True,
        )
        districts = logic.load_districts()["district"].tolist()
        found = st.selectbox("Search district", districts, index=None, placeholder="Search district…",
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
        (icon("warning", 22, RED), "#fbe6e3", "High risk districts", counts["high"],
         logic.change_text(counts["high"], before.get("high"))),
        (icon("flame", 22, "#9a6b00"), "#fdf3d6", "Medium risk districts", counts["medium"],
         logic.change_text(counts["medium"], before.get("medium"))),
        (icon("leaf", 22, "#4c7a26"), "#e9f1df", "Low risk districts", counts["low"],
         logic.change_text(counts["low"], before.get("low"))),
        (icon("satellite", 22, BUTTON), "#fbece0", "Satellite fires (last week)", fires,
         logic.change_text(fires, previous.get("fires"))),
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
    return (f"<span class='am-pill' style='color:{logic.RISK_TEXT[level]};background:{logic.RISK_HEX[level]}'>"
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
