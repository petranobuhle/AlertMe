"""The look of the website: colours, cards, sidebar, phone menu, banner, sign-in, maps.

Every public page uses these, so they all look the same. The pages themselves (page_*.py)
only decide *what* to show.

Pictures: 7 AI-generated illustrations made by Petra for AlertMe, saved small (WebP) in app/static/images/
and served by Streamlit (enableStaticServing in .streamlit/config.toml). They are labelled as
illustrations, never as photos of real places or events. Icons are tiny line drawings made in code
below. No emojis.
"""

import html
from datetime import datetime
from zoneinfo import ZoneInfo

import pydeck as pdk
import streamlit as st

import app_logic as logic
from app_common import auth, privacy_salt, save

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
    ("page_reports.py", "Reports", None, ":material/download:"),
    ("page_guidance.py", "Guidance", "Guidance", ":material/menu_book:"),
    ("page_resources.py", "Resources", None, ":material/library_books:"),
    ("page_settings.py", "Settings", None, ":material/settings:"),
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


# --- pictures (AI-generated illustrations; originals in images/, small copies in app/static/images/) ---
STATIC = "app/static/images"  # URL path where Streamlit serves app/static/images
FONTS = "app/static/fonts"
PICTURES = {  # file name -> alt text (what the picture shows, for people who can't see it)
    "hero": "Illustration: dry savanna grassland at sunset with trees, granite hills and distant smoke",
    "banner": "Illustration: dry grassland and trees at sunset",
    "veld-fire": "Illustration: a grass fire spreading across dry veld",
    "fireguard": "Illustration: a farmer with a hoe clearing a fireguard between dry grass and a maize field",
    "no-burn": "Illustration: a family working maize stalks into the soil and piling them for compost "
               "instead of burning them",
    "extension-officer": "Illustration: an extension officer talking with farmers under a tree",
    "homestead": "Illustration: a rural homestead with thatched huts and a cleared fireguard around it",
}
CONTACT = "pn.mahwadu.dev@gmail.com"
CONTACT_LINK = f"<a href='mailto:{CONTACT}'>{CONTACT}</a>"
COPYRIGHT = "© 2026 petranobuhle. All rights reserved."


def picture(name: str, css_class: str = "am-photo") -> str:
    """An <img> for one of our pictures, with alt text, loaded only when scrolled into view."""
    return (f"<img class='{css_class}' src='{STATIC}/{name}.webp' alt='{html.escape(PICTURES[name])}' "
            f"title='{html.escape(PICTURES[name])}' loading='lazy'>")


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

/* sign-in page: two panels, Inter / Inter Tight fonts stored in app/static/fonts (OFL licence) */
@font-face {{ font-family: "Inter"; font-style: normal; font-weight: 400 700; font-display: swap;
  src: url("{FONTS}/inter-latin.woff2") format("woff2"); }}
@font-face {{ font-family: "Inter Tight"; font-style: normal; font-weight: 600 800; font-display: swap;
  src: url("{FONTS}/inter-tight-latin.woff2") format("woff2"); }}
.st-key-authpage :not([data-testid="stIconMaterial"]):not(.material-symbols-rounded) {{
  font-family: "Inter", "Source Sans Pro", sans-serif; }}
.st-key-authbar {{ background: #fff; border-radius: 999px; padding: .55rem 1.4rem; }}
.st-key-authbar .am-logo {{ margin: 0; color: {INK}; }}
.st-key-authbar .stButton button p {{ color: {GREEN_2}; font-weight: 600; }}
.st-key-authcard {{ background: #fff; border-radius: 28px; padding: 2.6rem 2.8rem 2rem 2.8rem;
  margin-top: .8rem; box-shadow: 0 1px 2px rgba(0,0,0,.04); }}
.st-key-authpage h1.am-auth-title {{ font-family: "Inter Tight", "Inter", sans-serif !important; font-weight: 800;
  font-size: 2.6rem; line-height: 1.05; letter-spacing: -0.035em; color: {INK}; padding: 0; margin: 0 0 .5rem 0; }}
.am-auth-sub {{ color: {MUTED}; font-size: 1.08rem; margin-bottom: 1.2rem; }}
.st-key-authpage [data-testid="stTextInputRootElement"], .st-key-authpage [data-baseweb="input"],
.st-key-authpage [data-baseweb="select"] > div {{ border-radius: 999px !important; }}
.st-key-authpage [data-testid="stTextInputRootElement"] input {{ padding-left: 1.1rem; min-height: 2.9rem; }}
.st-key-authpage [data-testid="stSelectbox"] [role="group"] {{ border-radius: 999px !important;
  padding-left: .6rem; padding-right: .5rem; }}
.st-key-go_create, .st-key-go_signin {{ display: flex; justify-content: flex-end; }}
.st-key-authpage [data-testid="stFormSubmitButton"] button, .st-key-go_guest button,
.st-key-go_email button {{ border-radius: 999px; min-height: 3.1rem; font-size: 1.05rem; }}
.st-key-go_guest button, .st-key-go_email button {{ background: #eceee6; border: none; color: {INK}; }}
.st-key-go_guest button p, .st-key-go_email button p {{ font-weight: 600; font-size: 1.02rem; }}
.am-or {{ display: flex; align-items: center; gap: .9rem; color: {MUTED}; margin: .9rem 0 .4rem 0; }}
.am-or::before, .am-or::after {{ content: ""; flex: 1; border-top: 1px solid {LINE}; }}
.am-auth-side {{ background: {FOREST}; border-radius: 28px; padding: 2.8rem 2.6rem 2.4rem 2.6rem;
  color: #fff; overflow: hidden; position: relative; }}
.am-auth-side::before {{ content: ""; position: absolute; inset: 0; pointer-events: none;
  background: repeating-radial-gradient(circle at 110% -10%, transparent 0 46px,
              rgba(255,255,255,.05) 47px 48px); }}
.am-auth-side h2 {{ font-family: "Inter Tight", "Inter", sans-serif !important; font-weight: 800;
  font-size: 3.3rem !important; line-height: 1.02; letter-spacing: -0.04em; color: #fff !important;
  margin: 0 0 1rem 0; position: relative; }}
.am-auth-side p {{ color: #dfe8e2; font-size: 1.08rem; position: relative; }}
.am-auth-side .am-photo {{ border-radius: 20px; margin-top: 1.4rem; aspect-ratio: 4 / 3; position: relative;
  box-shadow: 0 18px 40px rgba(0,0,0,.35); }}
.am-auth-side small {{ color: #b9c8bf; display: block; margin-top: .7rem; position: relative; }}
@media (max-width: 640px) {{
  .st-key-authcard {{ padding: 1.6rem 1.2rem 1.2rem 1.2rem; border-radius: 22px; }}
  .st-key-authpage h1.am-auth-title {{ font-size: 2rem; }}
  .am-auth-side {{ padding: 1.8rem 1.4rem; }}
  .am-auth-side h2 {{ font-size: 2.3rem !important; }}
  .st-key-authbar {{ border-radius: 22px; padding: .5rem .9rem; }}
}}

/* forest-green top banner with greeting and district search */
.st-key-banner {{ background: linear-gradient(90deg, rgba(21,59,45,.96) 0%, rgba(21,59,45,.85) 45%,
                  rgba(21,59,45,.45) 100%), {FOREST} url("{STATIC}/banner.webp") center 62% / cover no-repeat;
                  border-radius: {RADIUS}; padding: 1.4rem 1.6rem 1.1rem 1.6rem; color: #fff; }}
.st-key-banner * {{ color: #fff; }}
.st-key-banner h1 {{ font-size: 1.8rem; margin: 0; padding: 0; color: #fff; }}
.st-key-banner [data-testid="stSelectbox"] {{ max-width: 460px; }}
.st-key-banner [data-baseweb="select"] > div {{ background: #fff; border-radius: 8px; }}
.st-key-banner [data-baseweb="select"] * {{ color: {INK} !important; }}
.am-top {{ display: flex; justify-content: flex-end; gap: .6rem; align-items: center; }}
.am-bell {{ background: rgba(255,255,255,.12); border-radius: 999px; padding: .25rem .7rem; font-size: .9rem;
           display: inline-flex; gap: .35rem; align-items: center; }}
.st-key-banner [data-testid="stButtonGroup"] button {{ background: transparent; border-color: rgba(255,255,255,.55); }}
.st-key-banner [data-testid="stButtonGroup"] button[aria-checked="true"] {{ background: #fff; border-color: #fff; }}
.st-key-banner [data-testid="stButtonGroup"] button[aria-checked="true"] * {{ color: {FOREST} !important; font-weight: 700; }}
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
.am-weather {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: .6rem 1rem; margin: .4rem 0 .6rem 0; }}
.am-weather b {{ font-size: 1.35rem; display: flex; gap: .35rem; align-items: center; white-space: nowrap; }}
.am-weather small {{ color: {MUTED}; }}
.st-key-card_weather .am-weather b {{ font-size: 1.12rem; gap: .25rem; }}

/* red Shona alert card */
.st-key-alertcard, .st-key-alertcard_phone {{ background: {RED_SOFT}; border: 1px solid #f0c8c2; border-left: 4px solid {RED};
                     border-radius: {RADIUS}; padding: 1.2rem 1.3rem; }}
.st-key-alertcard h3, .st-key-alertcard_phone h3 {{ color: {RED}; margin: 0 0 .5rem 0; font-size: 1.25rem; display: flex; gap: .45rem;
                        align-items: center; }}
.st-key-alertcard [data-testid="stPageLink"] a, .st-key-alertcard_phone [data-testid="stPageLink"] a {{ background: {RED}; border-radius: 8px; padding: .45rem 1rem;
                                                 display: inline-flex; }}
.st-key-alertcard [data-testid="stPageLink"] a *, .st-key-alertcard_phone [data-testid="stPageLink"] a * {{ color: #fff !important; font-weight: 600; }}

/* legend: colour + words, always together */
.am-legend span {{ display: inline-flex; align-items: center; gap: .4rem; margin: .15rem 1rem .15rem 0;
                  font-size: .88rem; }}
.am-legend i {{ width: 14px; height: 14px; border-radius: 3px; display: inline-block; flex-shrink: 0; }}

/* lists */
.am-row {{ display: flex; justify-content: space-between; align-items: center; padding: .55rem 0;
          border-bottom: 1px solid #efece4; font-size: .9rem; }}
.am-row:last-child {{ border-bottom: none; }}
.am-pill {{ border-radius: 5px; padding: .05rem .5rem; font-size: .75rem; font-weight: 700; }}

/* empty states, risk indicator, guidance, homepage */
.am-empty {{ border: 1px dashed {LINE}; border-radius: {RADIUS}; padding: 1.2rem; text-align: center;
            color: {MUTED}; background: #fbfaf6; }}
.am-empty b {{ color: {INK}; }}
.am-myrisk {{ background: #fff; border: 1px solid {LINE}; border-left: 6px solid; border-radius: {RADIUS};
             padding: .8rem 1rem; margin: .2rem 0 .6rem 0; }}
.am-myrisk-row {{ display: flex; gap: .8rem; align-items: center; margin-top: .3rem; font-size: 1.05rem; }}
.am-myrisk-dot {{ width: 44px; height: 44px; border-radius: 50%; flex-shrink: 0; }}
.am-tip {{ display: flex; gap: .7rem; padding: .55rem 0; border-bottom: 1px solid #efece4; }}
.am-tip:last-child {{ border-bottom: none; }}
.am-tip .n {{ background: {FOREST}; color: #fff; border-radius: 50%; width: 26px; height: 26px; flex-shrink: 0;
             display: flex; align-items: center; justify-content: center; font-size: .8rem; font-weight: 700; }}
.am-tip small {{ color: {MUTED}; display: block; }}
.am-tag {{ display: inline-block; border-radius: 5px; padding: 0 .45rem; font-size: .72rem; font-weight: 700;
          background: #e9efe9; color: {FOREST}; }}

/* homepage */
.st-key-topnav {{ background: {FOREST}; border-radius: {RADIUS}; padding: .8rem 1.2rem; }}
.st-key-topnav * {{ color: #fff; }}
.st-key-topnav .am-logo {{ margin: 0; }}
.am-navlinks {{ display: flex; gap: 1.6rem; justify-content: center; flex-wrap: wrap; }}
.am-navlinks a {{ color: #eef2ee !important; text-decoration: none; font-weight: 600; font-size: .95rem; }}
.am-navlinks a:hover {{ color: {ORANGE} !important; }}
.st-key-topnav .stButton button {{ background: #fff; color: {FOREST}; border: none; font-weight: 700; }}
.st-key-topnav .stButton button * {{ color: {FOREST} !important; }}
.st-key-hero {{ background: linear-gradient(90deg, rgba(12,34,26,.9) 0%, rgba(12,34,26,.62) 42%,
                rgba(12,34,26,.08) 100%), {FOREST} url("{STATIC}/hero.webp") center / cover no-repeat;
                border-radius: {RADIUS}; padding: 2.6rem 2.2rem 1.4rem 2.2rem; margin-top: .8rem; }}
.st-key-overview {{ background: rgba(12,34,26,.82); border: 1px solid rgba(255,255,255,.12); border-radius: {RADIUS};
                    padding: .9rem 1rem .6rem 1rem; margin-top: 1.4rem; }}
.am-overview-title {{ display: flex; gap: .8rem; align-items: baseline; color: #fff; }}
.am-overview-title b {{ color: #fff; font-size: 1.05rem; }}
.am-overview-title span {{ color: #c9d8cf; font-size: .85rem; }}
.st-key-overview .am-stat {{ background: rgba(255,255,255,.06); border-color: rgba(255,255,255,.14); }}
.st-key-overview .am-stat .label, .st-key-overview .am-stat .num {{ color: #fff; }}
.st-key-overview .am-stat .chg {{ color: #c9d8cf; }}
.st-key-hero h1 {{ color: #fff; font-size: 3rem; line-height: 1.08; margin: 0 0 1rem 0; padding: 0; }}
.am-lead {{ color: #dfe8e2; font-size: 1.15rem; line-height: 1.5; max-width: 34rem; }}
.am-small {{ color: #b9cbbf; font-size: .82rem; margin-top: .8rem; }}
.am-ghost {{ display: flex; justify-content: center; align-items: center; min-height: 2.5rem;
            border: 1px solid #fff; border-radius: 8px; color: #fff !important; text-decoration: none !important;
            font-weight: 600; }}
.am-ghost:hover {{ background: rgba(255,255,255,.08); }}
.am-anchor {{ position: relative; top: -1rem; }}
.am-steps, .am-users {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: .8rem; margin-bottom: 1rem; }}
.am-step {{ text-align: center; padding: .4rem .2rem; }}
.am-step .am-step-icon {{ margin: 0 auto .4rem auto; background: #fbece0; }}
.am-user-card {{ background: #fff; border: 1px solid {LINE}; border-radius: {RADIUS}; overflow: hidden; }}
.am-user-text {{ padding: .9rem 1rem 1rem 1rem; }}
.am-user-photo {{ width: 100%; aspect-ratio: 3 / 2; object-fit: cover !important; display: block; }}
.am-photo {{ width: 100%; aspect-ratio: 3 / 2; object-fit: cover !important; display: block; border-radius: {RADIUS}; }}
.am-photo-short {{ aspect-ratio: 16 / 7; margin-bottom: .3rem; }}
.am-photo-square {{ width: 100%; aspect-ratio: 1; object-fit: cover !important; display: block; border-radius: {RADIUS}; }}
.am-weather-col > div {{ text-align: center; }}
.am-weather-col b {{ justify-content: center; }}
.am-step h4, .am-user-card h4 {{ margin: .4rem 0 .3rem 0; padding: 0; font-size: 1.05rem; color: {INK}; }}
.am-step p, .am-user-card p {{ color: {MUTED}; font-size: .9rem; margin: 0; }}
.am-step-icon {{ width: 48px; height: 48px; border-radius: 50%; background: #e9efe9; display: flex;
                align-items: center; justify-content: center; margin-bottom: .5rem; }}
.am-user-card {{ border-bottom: 4px solid {GREEN_2}; }}
.am-shona {{ background: {RED_SOFT}; border-radius: 8px; padding: .7rem .9rem; margin-top: .6rem; font-size: .92rem; }}
.am-facts {{ display: grid; grid-template-columns: 1fr 1fr; gap: .8rem; margin-top: .6rem; }}
.am-facts b {{ font-size: 1.9rem; color: {RED}; display: block; line-height: 1.1; }}
.am-facts small {{ color: {MUTED}; }}
.st-key-cta {{ background: #fbece0; border: 1px solid #f1d5bd; border-radius: {RADIUS}; padding: 1.2rem 1.5rem; margin: .6rem 0 1rem 0; }}
.st-key-cta h3 {{ margin: 0; padding: 0; }}
.st-key-footer {{ background: {FOREST}; border-radius: {RADIUS}; padding: 1.6rem 1.8rem 1rem 1.8rem; color: #dfe8e2; }}
.st-key-footer * {{ color: #dfe8e2; }}
.st-key-footer b {{ color: #fff; }}
.st-key-footer a {{ color: #ffd19e !important; text-decoration: underline; }}
.st-key-footer_feedback button {{ background: {BUTTON}; border: none; border-radius: 8px; }}
.st-key-footer_feedback button:hover {{ background: #9a4717; }}
.st-key-footer_feedback button p {{ color: #fff !important; font-weight: 600; }}
.am-copyright {{ font-size: .75rem; opacity: .7; margin-top: 1.6rem; }}
.am-disclaimer {{ border-top: 1px solid rgba(255,255,255,.18); padding-top: .8rem; margin-top: .6rem; font-size: .85rem; }}
.am-weather-4 {{ grid-template-columns: repeat(4, 1fr); }}

/* phone-only parts: hidden on computers */
.st-key-bottomnav, .st-key-phonetiles, .st-key-alertcard_phone {{ display: none; }}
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
  .st-key-hero {{ padding: 1.4rem 1.1rem; }}
  .st-key-hero h1 {{ font-size: 2.1rem; }}
  .am-steps, .am-users {{ grid-template-columns: 1fr 1fr; }}
  .st-key-hero {{ background-position: 70% center; }}
  .am-overview-title {{ flex-direction: column; gap: 0; }}
  .am-weather-4 {{ grid-template-columns: 1fr 1fr; }}
  .st-key-topnav [data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap; align-items: center; }}
  .st-key-topnav [data-testid="stColumn"] {{ min-width: 0 !important; width: auto !important; flex: 1 1 auto !important; }}
  .st-key-topnav [data-testid="stColumn"]:nth-child(2) {{ display: none; }}
  .st-key-topnav [data-testid="stColumn"]:nth-child(3) {{ flex: 0 0 7rem !important; }}
  .st-key-banner [data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap; }}
  .am-stats {{ grid-template-columns: 1fr 1fr; gap: .55rem; }}
  .am-stat {{ padding: .7rem; gap: .5rem; }}
  .am-stat .icon {{ width: 36px; height: 36px; }}
  .am-stat .num {{ font-size: 1.4rem; }}
  .am-weather b {{ font-size: 1.1rem; gap: .25rem; }}
  .st-key-alertcard_phone {{ display: block; }}
  .st-key-alertcard {{ display: none; }}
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
  .st-key-bottomnav a * {{ color: {INK} !important; font-size: .72rem !important; }}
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


def language() -> str:
    """'sn' (Shona, the default) or 'en'. Changes the alert, greeting and guidance; menus stay English."""
    return st.session_state.get("language", "sn")


def language_switch(key: str = "language_switch") -> None:
    def changed():
        st.session_state.language = st.session_state[key] or language()

    st.session_state[key] = language()
    st.segmented_control("Language", list(logic.LANGUAGES), key=key, on_change=changed,
                         format_func=logic.LANGUAGES.get, label_visibility="collapsed")


def empty_state(title: str, text: str) -> None:
    """Shown when there is nothing to list (not an error)."""
    st.markdown(f"<div class='am-empty'><b>{html.escape(title)}</b><br>{html.escape(text)}</div>",
                unsafe_allow_html=True)


def load_or_stop(load, *args):
    """Read a data file; if it is missing or broken, say so with a Retry button instead of crashing."""
    try:
        return load(*args)
    except Exception:
        with card("dataerror"):
            st.markdown(f"### {icon('warning', 22, RED)} No data available", unsafe_allow_html=True)
            st.write("We couldn't read the forecast files for this page. Please try again later.")
            if st.button("Retry", key=f"retry_{load.__name__}"):
                st.rerun()
        st.stop()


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
    """Top bar of the inner pages: title, dates, language (the Overview page has the green banner instead)."""
    phone_bar()
    left, right = st.columns([3, 1], vertical_alignment="bottom")
    with left:
        st.markdown(f"## {html.escape(title)}")
        st.caption(subtitle)
    with right:
        language_switch(f"language_{title}")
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
        st.markdown(f"<div class='am-copyright'>{COPYRIGHT}</div>", unsafe_allow_html=True)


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
    """Green banner: language, bell and initials, greeting, district search with its risk level."""
    greeting = alert.get("greeting", {})
    hello = greeting.get(greeting_part(), "")
    name = html.escape(tester["first_name"])
    with st.container(key="banner"):
        top_left, top_right = st.columns([3, 2], vertical_alignment="center")
        with top_left:
            language_switch("language_banner")
        top_right.markdown(
            f"<div class='am-top'><span class='am-bell'>{icon('bell', 16)} {alert_count} on alert</span>"
            f"<span class='am-avatar am-computer-only'>{html.escape(initials(tester))}</span></div>",
            unsafe_allow_html=True)
        st.markdown(
            f"<h1>{html.escape(hello.rstrip('!'))}<span class='am-computer-only' style='display:inline'>, {name}</span></h1>"
            f"<div>{html.escape(greeting.get('subtitle', ''))}</div>",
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


def plural(n: int, word: str) -> str:
    """plural(1, 'district') -> '1 district'; plural(3, 'district') -> '3 districts'."""
    return f"{n:,} {word}{'' if n == 1 else 's'}"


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


def tips(items: list[dict]) -> None:
    """Numbered guidance tips: bold title, then one plain sentence."""
    st.markdown("".join(
        f"<div class='am-tip'><span class='n'>{n}</span><div><b>{html.escape(tip['title'])}</b>"
        f"<small>{html.escape(tip['text'])}</small></div></div>" for n, tip in enumerate(items, 1)),
        unsafe_allow_html=True)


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


LAYERS = {"districts": "Risk by district", "squares": "Risk by 11 km square", "fires": "Satellite fires last week"}
HIDDEN = [228, 226, 218, 140]  # risk levels switched off by the filter


def risk_map(forecast, key: str, height: int = 470, layer: str = "districts", levels=None,
             detections=None) -> str | None:
    """The Zimbabwe map. Districts can be clicked: returns the district clicked (or None).

    layer:  'districts', 'squares' or 'fires' (last week's satellite detections over the district map)
    levels: risk levels to colour (the rest are drawn pale grey); None = all
    """
    levels = list(logic.RISK_ORDER) if levels is None else list(levels)
    shapes = logic.district_map(forecast)
    for feature in shapes["features"]:
        props = feature["properties"]
        level = props.get("level", "").lower()
        if level in logic.RISK_ORDER and level not in levels:
            props["colour"] = HIDDEN
        if layer == "fires":  # fires on top: districts pale so the dots stand out
            props["colour"] = [240, 238, 230, 200]
    layers = [pdk.Layer("GeoJsonLayer", shapes, id="districts", get_fill_color="properties.colour",
                        get_line_color=[90, 90, 90, 120] if layer == "fires" else [255, 255, 255, 170],
                        line_width_min_pixels=0.6, pickable=True, auto_highlight=True,
                        highlight_color=[21, 59, 45, 90])]
    tooltip = {"html": "<b>{district}</b><br/><b>{words}</b><br/>{detail}"}
    if layer == "squares":
        squares = logic.square_polygons(forecast[forecast["risk"].isin(levels)])
        squares["words"] = squares["risk"].map(logic.RISK_WORDS)
        squares["detail"] = squares["province"]
        layers.append(pdk.Layer("PolygonLayer", squares, id="squares", get_polygon="polygon",
                                get_fill_color="colour", stroked=False, pickable=True))
    if layer == "fires" and detections is not None:
        dots = detections.assign(words="Satellite fire " + detections["date"] + " " + detections["time"],
                                 detail="Confidence: " + detections["confidence"])
        layers.append(pdk.Layer("ScatterplotLayer", dots, id="fires", get_position=["lon", "lat"],
                                get_fill_color=[200, 61, 50, 200], get_radius=1500, radius_min_pixels=2.5,
                                pickable=True))
    event = st.pydeck_chart(
        pdk.Deck(layers=layers + [CITY_LAYER], initial_view_state=VIEW, map_style=None, tooltip=tooltip),
        height=height, width="stretch", on_select="rerun", selection_mode="single-object", key=key,
    )
    picked = (event.selection.objects or {}).get("districts") if event and event.selection else None
    return picked[0].get("district") if picked else None


def district_panel(forecast, weather, district: str) -> None:
    """What we know about one district this week (shown when it is clicked or searched)."""
    summary = logic.district_summary(forecast)
    row = summary[summary["district"] == district]
    if row.empty:
        st.info(f"{district} is a town area with no 11 km forecast square: see the district around it.")
        return
    row = row.iloc[0]
    fires = int(forecast.loc[forecast["district"] == district, "fires_last_week"].sum())
    st.markdown(f"**{html.escape(district)}**, {html.escape(row['province'])}: {pill(row['level'])} "
                f"{html.escape(logic.RISK_WORDS[row['level']])}", unsafe_allow_html=True)
    lines = [f"{row['high']} high and {row['medium']} medium of {row['squares']} squares",
             f"{fires:,} satellite fires last week"]
    mine = weather[weather["district"] == district]
    if not mine.empty:
        w = mine.iloc[0]
        lines.append(f"Last week: hottest {w['hottest_c']:.0f}°C, humidity {w['humidity_pct']:.0f}%, "
                     f"wind up to {w['wind_max_kmh']:.0f} km/h, rain {w['rain_mm']:.0f} mm")
    st.markdown("<div class='am-muted'>" + "<br>".join(html.escape(x) for x in lines) + "</div>",
                unsafe_allow_html=True)


def my_risk(tester: dict, forecast, week_text: str) -> None:
    """Big risk indicator for the tester's own district (phones)."""
    level = logic.district_level(forecast, tester["district"])
    if level is None:
        return
    st.markdown(
        f"<div class='am-phone-only'><div class='am-myrisk' style='border-color:{logic.RISK_HEX[level]}'>"
        f"<div class='am-muted'>Your district this week ({html.escape(week_text)})</div>"
        f"<div class='am-myrisk-row'><span class='am-myrisk-dot' style='background:{logic.RISK_HEX[level]}'></span>"
        f"<div><b>{html.escape(tester['district'])}</b><br>{html.escape(logic.RISK_WORDS[level])}</div></div>"
        "</div></div>", unsafe_allow_html=True)


# --- sign-in: an account (email + password, Supabase Auth) or a guest (name, role, district) ----

AUTH_MODES = {"signin": "Sign in", "create": "Create account", "guest": "Continue as guest"}
MAX_FAILED_SIGN_INS, FAILED_WINDOW_S = 5, 300

PRIVACY_TEXT = (
    "**What we collect and why:** your name, role and district, which pages you open, and your "
    "feedback. We use it only to improve this test of AlertMe. Your name is never shown in reports "
    f"or downloads. You can ask us to delete your data at any time: {CONTACT}."
)
ACCOUNT_PRIVACY = (" If you create an account, your email and password are kept by our sign-in service "
                   "(Supabase). Your password is stored only in scrambled form: nobody, including us, can read it.")


def _start(key: str, name: str, role: str, district: str, email: str = "") -> None:
    """Record the sign-in and open the app."""
    if save("sign_ins", {"tester_key": key, "name": name, "role": role, "district": district, "consent": True}):
        st.session_state.tester = {"key": key, "role": role, "district": district,
                                   "first_name": name.split()[0], "email": email}
        st.session_state.signing_in = False
        st.session_state.pop("failed_sign_ins", None)
        st.rerun()


def _go_to_sign_in(note: tuple[str, str], email: str = "") -> None:
    # A widget's value can't change after it is drawn in this run, so ask for it before the next run
    st.session_state.auth_mode_next = "signin"
    st.session_state.signin_email_next = email
    st.session_state.auth_note = note
    st.rerun()


def _too_many_failed_sign_ins() -> bool:
    now = datetime.now().timestamp()
    recent = [t for t in st.session_state.get("failed_sign_ins", []) if now - t < FAILED_WINDOW_S]
    st.session_state.failed_sign_ins = recent
    return len(recent) >= MAX_FAILED_SIGN_INS


def _account_sign_in(auth, salt: str, provinces: dict) -> None:
    with st.form("account_sign_in", border=False):
        email = st.text_input("Email", key="signin_email", autocomplete="email", max_chars=254)
        password = st.text_input("Password", type="password", autocomplete="current-password",
                                 max_chars=logic.MAX_PASSWORD)
        submitted = st.form_submit_button("Sign in", type="primary", width="stretch")
    if not submitted:
        return
    if _too_many_failed_sign_ins():
        st.warning("Too many wrong tries. Please wait 5 minutes and try again.")
        return
    errors = logic.email_errors(email) + ([] if password else ["Please enter your password."])
    for error in errors:
        st.warning(error)
    if errors:
        return
    result = auth.sign_in(email.strip(), password)
    if result.status == "signed_in":
        profile = result.profile
        name, role, district = str(profile.get("name", "")).strip(), profile.get("role"), profile.get("district")
        if logic.sign_in_errors(name, role, district, True) or district not in provinces:
            st.error(f"Your account is missing your name, role or district. Please contact us: {CONTACT}.")
            return
        _start(logic.account_key(result.user_id, salt), name, role, district, result.email)
        return
    if result.status == "wrong_password":
        st.session_state.failed_sign_ins.append(datetime.now().timestamp())
    st.warning({
        "wrong_password": "Wrong email or password. Please try again.",
        "not_confirmed": "Please confirm your email first: open the link we sent you, then sign in.",
        "rate_limited": "Too many tries just now. Please wait a few minutes and try again.",
    }.get(result.status, "Sorry, we couldn't reach the sign-in service. Please try again in a minute."))


def _create_account(auth, districts) -> None:
    provinces = dict(zip(districts["district"], districts["province"]))
    with st.form("create_account", border=False):
        name = st.text_input("Your name", max_chars=logic.MAX_NAME)
        role = st.selectbox("Your role", logic.ROLES, index=None, placeholder="Choose your role")
        district = st.selectbox("Your district", districts["district"].tolist(), index=None,
                                placeholder="Choose your district",
                                format_func=lambda d: f"{d} ({provinces[d]})")
        email = st.text_input("Email", autocomplete="email", max_chars=254)
        password = st.text_input(f"Password (at least {logic.MIN_PASSWORD} characters)", type="password",
                                 autocomplete="new-password", max_chars=logic.MAX_PASSWORD)
        password_again = st.text_input("Type the password again", type="password",
                                       autocomplete="new-password", max_chars=logic.MAX_PASSWORD)
        st.markdown(PRIVACY_TEXT + ACCOUNT_PRIVACY)
        consent = st.checkbox("I agree to take part in this test and for my answers to be stored as described.")
        submitted = st.form_submit_button("Create account", type="primary", width="stretch")
    if not submitted:
        return
    errors = logic.account_errors(name, role, district, email, password, password_again, consent)
    for error in errors:
        st.warning(error)
    if errors:
        return
    email = email.strip()
    result = auth.sign_up(email, password, {"name": name.strip(), "role": role, "district": district,
                                             "consent": True})
    if result.status == "already_exists":
        _go_to_sign_in(("info", "You already have an account with this email. Please sign in."), email)
    elif result.status == "check_email":
        _go_to_sign_in(("success", f"Almost done! We sent a link to {email}. Open it to confirm your "
                                   "email, then come back here and sign in."), email)
    elif result.status == "signed_in":
        _go_to_sign_in(("success", "Your account is ready. Please sign in."), email)
    else:
        st.warning({
            "weak_password": "Please choose a stronger password: longer, with letters and numbers.",
            "invalid_email": "Please check your email address.",
            "rate_limited": "Too many sign-up emails were sent in the last hour. Please try again later, "
                            "or continue as a guest for now.",
        }.get(result.status, "Sorry, we couldn't create your account just now. Please try again in a minute."))


def _guest(salt: str, districts) -> None:
    provinces = dict(zip(districts["district"], districts["province"]))
    with st.form("sign_in", border=False):
        name = st.text_input("Your name", max_chars=logic.MAX_NAME)
        role = st.selectbox("Your role", logic.ROLES, index=None, placeholder="Choose your role")
        district = st.selectbox("Your district", districts["district"].tolist(), index=None,
                                placeholder="Choose your district",
                                format_func=lambda d: f"{d} ({provinces[d]})")
        st.markdown(PRIVACY_TEXT)
        consent = st.checkbox("I agree to take part in this test and for my answers to be stored as described.")
        submitted = st.form_submit_button("Continue as guest", type="primary", width="stretch")
    if submitted:
        errors = logic.sign_in_errors(name, role, district, consent)
        for error in errors:
            st.warning(error)
        if not errors:
            _start(logic.tester_key(name, district, salt), name.strip(), role, district)


AUTH_TEXT = {
    "signin": ("Welcome back", "Sign in with your email and password."),
    "create": ("Create your account", "Free. Get this week's fire risk for your district."),
    "guest": ("Continue as a guest", "No email needed. AlertMe won't remember you next time."),
}


def set_auth_mode(mode: str) -> None:
    st.session_state.auth_mode = mode
    st.session_state.scroll_top = True


SCROLL_TOP = """<script>
const doc = window.parent.document;
for (const s of ['[data-testid="stMain"]', '[data-testid="stAppViewContainer"]', 'section.main']) {
  const el = doc.querySelector(s); if (el) el.scrollTo(0, 0);
}
window.parent.scrollTo(0, 0);
</script>"""


def sign_in_form() -> None:
    salt = privacy_salt()
    if salt is None:
        st.error("The app isn't fully set up (privacy salt missing in secrets). Please contact the team.")
        return

    districts = logic.load_districts()
    provinces = dict(zip(districts["district"], districts["province"]))
    state = st.session_state
    if "auth_mode_next" in state:
        state.auth_mode = state.pop("auth_mode_next")
        state.signin_email = state.pop("signin_email_next", "")
    if state.get("auth_mode") not in AUTH_MODES:
        state.auth_mode = "signin"
    mode = state.auth_mode
    if state.pop("scroll_top", False):
        st.iframe(SCROLL_TOP, height=1)  # our own fixed script, never user input

    with st.container(key="authpage"):
        form_col, side_col = st.columns([1, 1.05], gap="large")
    with form_col:
        with st.container(key="authbar"):
            left, right = st.columns([1, 1.3], vertical_alignment="center")
            left.markdown(LOGO_HTML.replace("<small>Zimbabwe Veld Fire Risk</small>", ""), unsafe_allow_html=True)
            if mode == "signin":
                right.button("New here? Create account", key="go_create", type="tertiary",
                             on_click=set_auth_mode, args=("create",))
            else:
                right.button("Have an account? Log in", key="go_signin", type="tertiary",
                             on_click=set_auth_mode, args=("signin",))
        st.button("← Back to the homepage", key="back_home", type="tertiary",
                  on_click=lambda: st.session_state.update(signing_in=False, after_sign_in=None))
        with st.container(key="authcard"):
            title, subtitle = AUTH_TEXT[mode]
            st.markdown(f"<h1 class='am-auth-title'>{title}</h1><div class='am-auth-sub'>{subtitle}</div>",
                        unsafe_allow_html=True)
            note = state.pop("auth_note", None)
            if note:
                (st.success if note[0] == "success" else st.info)(note[1])
            if mode == "guest":
                _guest(salt, districts)
                st.markdown("<div class='am-or'>or</div>", unsafe_allow_html=True)
                st.button("Use my email instead", key="go_email", width="stretch",
                          on_click=set_auth_mode, args=("signin",))
            else:
                st.button("Continue as a guest (no email needed)", key="go_guest", width="stretch",
                          on_click=set_auth_mode, args=("guest",))
                st.markdown("<div class='am-or'>or with your email</div>", unsafe_allow_html=True)
                if mode == "create":
                    _create_account(auth(), districts)
                else:
                    _account_sign_in(auth(), salt, provinces)
    with side_col:
        st.markdown(
            "<div class='am-auth-side'><h2>Know the risk.<br>Protect your land.</h2>"
            "<p>Every Monday, AlertMe shows where veld fires are likely in the coming week, from NASA "
            "satellite and weather data.</p>"
            f"{picture('fireguard')}<small>{COPYRIGHT}</small></div>", unsafe_allow_html=True)
