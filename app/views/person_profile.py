"""Profile — Visitor-Editable Profile, Circular Photo Upload & Scouting Watchlist."""

from __future__ import annotations

import base64
import json
from pathlib import Path

import streamlit as st

from data_loader import load_core_tables
from styles import render_page_header

APP_DIR = Path(__file__).resolve().parents[1]
ASSETS_DIR = APP_DIR / "assets"
DATA_DIR = APP_DIR.parent / "data"
PROFILE_JSON = DATA_DIR / "visitor_profile.json"
AVATAR_PNG = DATA_DIR / "visitor_avatar.png"

tables = load_core_tables()
dim_player = tables["dim_player"]
career_df = tables["agg_player_career"]


def _load_saved_profile() -> dict:
    if PROFILE_JSON.exists():
        try:
            return json.loads(PROFILE_JSON.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


saved = st.session_state.get("visitor_profile") or _load_saved_profile()
if not saved and "visitor_profile" not in st.session_state:
    st.session_state["visitor_profile"] = {}

if "visitor_photo_b64" not in st.session_state:
    if AVATAR_PNG.exists():
        st.session_state["visitor_photo_b64"] = base64.b64encode(AVATAR_PNG.read_bytes()).decode("ascii")
    else:
        st.session_state["visitor_photo_b64"] = None

render_page_header(
    kicker="Visitor Account & Preferences",
    title="Profile",
    subtitle="Enter your name, upload a profile photo, and save your personal IPL scouting watchlist.",
)

# ----------------------------------------------------------------------------
# Section 1: Live Circular Profile Card Preview
# ----------------------------------------------------------------------------
col_avatar, col_summary = st.columns([1, 2.3], gap="large", vertical_alignment="center")

with col_avatar:
    photo_b64 = st.session_state.get("visitor_photo_b64")
    if photo_b64:
        st.markdown(
            f'<img class="profile-avatar-lg" src="data:image/png;base64,{photo_b64}" alt="Profile Photo" />',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            """
            <div class="profile-avatar-placeholder">
                <svg width="56" height="56" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path>
                    <circle cx="12" cy="7" r="4"></circle>
                </svg>
            </div>
            """,
            unsafe_allow_html=True,
        )

with col_summary:
    disp_name = saved.get("name", "").strip() or "Welcome, Visitor"
    disp_role = saved.get("role", "").strip() or "Add your role or cricket interest below"
    disp_org = saved.get("org", "").strip()
    disp_loc = saved.get("location", "").strip()
    meta_line = " · ".join(x for x in [disp_org, disp_loc] if x) or "Profile not saved yet"
    disp_bio = saved.get("bio", "").strip() or (
        "Complete the form below to personalize your CRICMETRIX workspace, upload a circular "
        "profile photo, and save your favorite IPL players."
    )

    st.markdown(
        f"""
        <div class="editorial-card">
            <div class="editorial-eyebrow">{meta_line}</div>
            <div class="hero-title" style="font-size:1.75rem; margin-bottom:0.25rem;">{disp_name}</div>
            <div style="font-size:0.96rem; font-weight:600; color:#B45309; margin-bottom:0.8rem;">
                {disp_role}
            </div>
            <div class="editorial-body">{disp_bio}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

# ----------------------------------------------------------------------------
# Section 2: Visitor Profile Entry & Photo Upload Form
# ----------------------------------------------------------------------------
st.markdown('<div class="section-label">Enter & Save Your Profile</div>', unsafe_allow_html=True)

with st.form("visitor_profile_form"):
    f1, f2 = st.columns(2, gap="medium")
    with f1:
        in_name = st.text_input(
            "Enter your name",
            value=saved.get("name", ""),
            placeholder="e.g. Rohan Verma",
        )
        in_org = st.text_input(
            "Team / Organization (optional)",
            value=saved.get("org", ""),
            placeholder="e.g. Analytics Club or Favorite IPL Team",
        )
    with f2:
        in_role = st.text_input(
            "Your role or title (optional)",
            value=saved.get("role", ""),
            placeholder="e.g. Cricket Analyst, Data Scientist, Fan",
        )
        in_loc = st.text_input(
            "City / Country (optional)",
            value=saved.get("location", ""),
            placeholder="e.g. Mumbai, India",
        )

    in_bio = st.text_area(
        "About you / Scouting notes (optional)",
        value=saved.get("bio", ""),
        placeholder="Write a short note about the IPL stats or players you follow...",
        height=90,
    )

    uploaded_photo = st.file_uploader(
        "Add photo (displayed in a circle across your profile and top navbar)",
        type=["png", "jpg", "jpeg"],
    )

    b_save, b_clear = st.columns([1, 1])
    with b_save:
        submit_save = st.form_submit_button("Save Profile", type="primary", width="stretch")
    with b_clear:
        submit_clear = st.form_submit_button("Clear Saved Profile", width="stretch")

if submit_save:
    new_profile = {
        "name": in_name.strip(),
        "role": in_role.strip(),
        "org": in_org.strip(),
        "location": in_loc.strip(),
        "bio": in_bio.strip(),
        "watchlist": saved.get("watchlist", []),
        "pref_discipline": saved.get("pref_discipline", "Batting"),
        "pref_min_balls": saved.get("pref_min_balls", 100),
    }
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    PROFILE_JSON.write_text(json.dumps(new_profile, indent=2), encoding="utf-8")
    st.session_state["visitor_profile"] = new_profile

    if uploaded_photo is not None:
        img_bytes = uploaded_photo.getvalue()
        AVATAR_PNG.write_bytes(img_bytes)
        st.session_state["visitor_photo_b64"] = base64.b64encode(img_bytes).decode("ascii")

    st.success("Profile saved.")
    st.rerun()

if submit_clear:
    if PROFILE_JSON.exists():
        PROFILE_JSON.unlink()
    if AVATAR_PNG.exists():
        AVATAR_PNG.unlink()
    st.session_state["visitor_profile"] = {}
    st.session_state["visitor_photo_b64"] = None
    st.info("Saved profile cleared.")
    st.rerun()

# ----------------------------------------------------------------------------
# Section 3: Personal Scouting Watchlist
# ----------------------------------------------------------------------------
st.markdown('<div class="section-label">Your Pinned Player Watchlist</div>', unsafe_allow_html=True)

all_players = dim_player["player_name"].tolist()
current_wl = [p for p in saved.get("watchlist", []) if p in all_players]
updated_watchlist = st.multiselect(
    "Choose IPL players to pin to your profile",
    options=all_players,
    default=current_wl,
    max_selections=6,
)

if updated_watchlist != current_wl:
    updated_prof = dict(saved)
    updated_prof["watchlist"] = updated_watchlist
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    PROFILE_JSON.write_text(json.dumps(updated_prof, indent=2), encoding="utf-8")
    st.session_state["visitor_profile"] = updated_prof

if updated_watchlist:
    wl_cols = st.columns(min(3, len(updated_watchlist)), gap="medium")
    for idx, pname in enumerate(updated_watchlist):
        row = career_df[career_df["player_name"] == pname]
        if row.empty:
            continue
        r = row.iloc[0]
        with wl_cols[idx % len(wl_cols)]:
            role = r["primary_role_inferred"]
            franchise = r["primary_franchise"] if str(r["primary_franchise"]) != "nan" else "IPL"
            st.markdown(
                f"""
                <div class="editorial-card" style="min-height:auto;">
                    <div class="editorial-eyebrow">{role} &middot; {franchise}</div>
                    <div class="editorial-h3">{pname}</div>
                    <div class="editorial-body">Matches: {int(r['matches_played'])} &middot; Span: {int(r['debut_season'])}–{int(r['latest_season'])}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button(f"Open {pname} Card", key=f"wl_open_{pname}", width="stretch"):
                st.session_state["selected_player_id"] = r["player_id"]
                st.session_state["selected_player_name"] = pname
                st.switch_page("views/player_profile.py")
else:
    st.info("Select players above to pin them to your personal watchlist.")

# ----------------------------------------------------------------------------
# Section 4: Workspace Preferences & Visual Context
# ----------------------------------------------------------------------------
st.markdown('<div class="section-label">Workspace Preferences</div>', unsafe_allow_html=True)

p_left, p_right = st.columns([1.2, 1], gap="large", vertical_alignment="center")
with p_left:
    with st.container(key="prefs_card"):
        st.markdown("**Default Analytical Preferences**")
        pref_disc = st.radio(
            "Preferred Default Discipline",
            options=["Batting", "Bowling"],
            index=0 if saved.get("pref_discipline", "Batting") == "Batting" else 1,
            horizontal=True,
        )
        pref_balls = st.slider(
            "Default Minimum Qualification (Balls)",
            min_value=50,
            max_value=300,
            value=int(saved.get("pref_min_balls", 100)),
            step=25,
        )
        if st.button("Save Preferences", width="stretch"):
            updated_prof = dict(st.session_state.get("visitor_profile", {}))
            updated_prof["pref_discipline"] = pref_disc
            updated_prof["pref_min_balls"] = pref_balls
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            PROFILE_JSON.write_text(json.dumps(updated_prof, indent=2), encoding="utf-8")
            st.session_state["visitor_profile"] = updated_prof
            st.success("Preferences saved.")

with p_right:
    st.image(
        str(ASSETS_DIR / "stadium_hero.jpg"),
        caption="CRICMETRIX Workspace",
        width="stretch",
    )

# ----------------------------------------------------------------------------
# Footer
# ----------------------------------------------------------------------------
st.markdown(
    """
    <div class="site-footer">
        <div><strong>CRICMETRIX</strong> &middot; Python &middot; Oracle SQL &middot; Power BI</div>
        <div>Your profile and photo are stored locally in this workspace when saved.</div>
    </div>
    """,
    unsafe_allow_html=True,
)
