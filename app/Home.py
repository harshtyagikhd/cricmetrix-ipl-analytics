"""CRICMETRIX — Horizontal Top-Navbar Router with Circular Person Monogram Navigation."""

from __future__ import annotations

import base64
import json
import sys
from pathlib import Path

import streamlit as st

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR.parent / "data"
PROFILE_JSON = DATA_DIR / "visitor_profile.json"
AVATAR_PNG = DATA_DIR / "visitor_avatar.png"

if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from styles import inject_editorial_css

st.set_page_config(
    page_title="CRICMETRIX",
    layout="wide",
    initial_sidebar_state="collapsed",
)


def _load_visitor_state() -> tuple[dict, str | None]:
    """Load persisted visitor profile and optional circular avatar photo."""
    if "visitor_profile" not in st.session_state:
        if PROFILE_JSON.exists():
            try:
                st.session_state["visitor_profile"] = json.loads(
                    PROFILE_JSON.read_text(encoding="utf-8")
                )
            except Exception:
                st.session_state["visitor_profile"] = {}
        else:
            st.session_state["visitor_profile"] = {}

    if "visitor_photo_b64" not in st.session_state:
        if AVATAR_PNG.exists():
            st.session_state["visitor_photo_b64"] = base64.b64encode(
                AVATAR_PNG.read_bytes()
            ).decode("ascii")
        else:
            st.session_state["visitor_photo_b64"] = None

    return st.session_state["visitor_profile"], st.session_state["visitor_photo_b64"]


visitor_profile, visitor_photo_b64 = _load_visitor_state()
visitor_name = visitor_profile.get("name", "").strip()
initials = "".join(part[0].upper() for part in visitor_name.split()[:2]) if visitor_name else ""

# All routes registered (person_profile is accessed strictly via the circular monogram icon)
page_specs = [
    ("views/home_landing.py", "Home", "home", True),
    ("views/league_overview.py", "Overview", "overview", False),
    ("views/player_profile.py", "Player Profile", "players", False),
    ("views/player_comparison.py", "Comparison", "compare", False),
    ("views/season_leaderboards.py", "Leaderboards", "rankings", False),
    ("views/data_quality_audit.py", "Data Audit", "audit", False),
    ("views/person_profile.py", "Visitor Profile", "visitor", False),
]

st_pages = {
    path: st.Page(path, title=label, url_path=slug, default=is_def)
    for path, label, slug, is_def in page_specs
}

pg = st.navigation(list(st_pages.values()), position="hidden")

active_path = "views/home_landing.py"
for path, page_obj in st_pages.items():
    if pg.url_path == page_obj.url_path:
        active_path = path
        break

inject_editorial_css(
    visitor_photo_b64=visitor_photo_b64,
    has_initials=bool(initials and not visitor_photo_b64),
    profile_active=(active_path == "views/person_profile.py"),
)

# Clean horizontal top navbar: Bold CRICMETRIX | 6 Workspace Tabs | Circular Person Monogram (no three dots)
with st.container(key="top_navbar"):
    nav_cols = st.columns([2.05, 0.85, 1.0, 1.35, 1.2, 1.35, 1.2, 0.55], vertical_alignment="center")

    with nav_cols[0]:
        st.markdown('<span class="brand-name">CRICMETRIX</span>', unsafe_allow_html=True)

    for idx, (path, label, slug, _) in enumerate(page_specs[:6], start=1):
        with nav_cols[idx]:
            btn_type = "primary" if active_path == path else "secondary"
            if st.button(label, key=f"topnav_{slug}", type=btn_type, width="stretch"):
                st.switch_page(st_pages[path])

    with nav_cols[7]:
        monogram_label = initials if (initials and not visitor_photo_b64) else "\u200b"
        if st.button(monogram_label, key="monogram_trigger", help="Open Profile"):
            st.switch_page(st_pages["views/person_profile.py"])

pg.run()
