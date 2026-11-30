"""Home — CRICMETRIX Website Overview, Methodology & Visual Guide."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

ASSETS_DIR = Path(__file__).resolve().parents[1] / "assets"

# ----------------------------------------------------------------------------
# Section 1: Hero Banner with Editorial Stadium Photography
# ----------------------------------------------------------------------------
hero_left, hero_right = st.columns([1.25, 1], gap="large", vertical_alignment="center")

with hero_left:
    st.markdown(
        """
        <div class="hero-kicker">CRICMETRIX</div>
        <h1 class="hero-title">Where Delivery-Level Telemetry Meets Official Cricket Governance</h1>
        <p class="hero-lead">
            CRICMETRIX is a multi-page sports analytics website engineered to turn
            Indian Premier League match archives into auditable player evaluations,
            phase-level match-up profiles, and enterprise BI datasets.
        </p>
        """,
        unsafe_allow_html=True,
    )
    st.write("")
    cta1, cta2 = st.columns(2)
    with cta1:
        if st.button("Explore League Overview", type="primary", width="stretch"):
            st.switch_page("views/league_overview.py")
    with cta2:
        if st.button("Explore Player Profiles", width="stretch"):
            st.switch_page("views/player_profile.py")

with hero_right:
    st.image(
        str(ASSETS_DIR / "stadium_hero.jpg"),
        caption="Built for franchise analysts, scouts, and BI architects.",
        width="stretch",
    )

# ----------------------------------------------------------------------------
# Section 2: About This Website
# ----------------------------------------------------------------------------
st.markdown('<div class="section-label">About CRICMETRIX</div>', unsafe_allow_html=True)

p1, p2, p3 = st.columns(3, gap="medium")
with p1:
    st.markdown(
        """
        <div class="editorial-card">
            <div class="editorial-eyebrow">01 &middot; Trusted Lineage</div>
            <div class="editorial-h3">Verified Upstream Source</div>
            <div class="editorial-body">
                Built directly on structured Cricsheet match archives and registry identifiers
                rather than fragile HTML scrapes, preserving exact player, venue, and franchise
                continuity across every era of the league.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with p2:
    st.markdown(
        """
        <div class="editorial-card">
            <div class="editorial-eyebrow">02 &middot; Domain Accuracy</div>
            <div class="editorial-h3">MCC Laws First</div>
            <div class="editorial-body">
                Separates legal deliveries from wides and no-balls, isolates Super Overs from
                regular career records, and distinguishes retired hurt from retired out so every
                average and economy rate is defensible.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with p3:
    st.markdown(
        """
        <div class="editorial-card">
            <div class="editorial-eyebrow">03 &middot; Multi-Layer Delivery</div>
            <div class="editorial-h3">Warehouse to Web</div>
            <div class="editorial-body">
                Combines a Python ETL pipeline, Oracle 19c/21c Star Schema DDL, Power BI DAX
                semantic modeling, and this multi-page interactive web workspace under one
                reproducible codebase.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

# ----------------------------------------------------------------------------
# Section 3: Craft & Analytical Methodology
# ----------------------------------------------------------------------------
st.markdown('<div class="section-label">Analytical Methodology & Domain Craft</div>', unsafe_allow_html=True)

m_img, m_text = st.columns([1, 1.3], gap="large", vertical_alignment="center")
with m_img:
    st.image(
        str(ASSETS_DIR / "cricket_craft.jpg"),
        caption="Every delivery is classified by match phase, legal status, and dismissal rule.",
        width="stretch",
    )

with m_text:
    st.markdown(
        """
        <div class="editorial-card">
            <div class="editorial-eyebrow">How Metrics Are Governed</div>
            <div class="editorial-h3">Designed for Tactical Context, Not Raw Totals</div>
            <div class="editorial-body">
                <p>
                    Surface-level scorecards hide how T20 matches are actually won. A high strike
                    rate in the Powerplay fielding restrictions carries different tactical value than
                    accelerating against spin in the middle overs or containing boundaries at the death.
                </p>
                <p>
                    Inside CRICMETRIX, every innings is segmented into three tactical windows&mdash;
                    <strong>Powerplay (Overs 1–6)</strong>, <strong>Middle (Overs 7–15)</strong>, and
                    <strong>Death (Overs 16–20)</strong>&mdash;while preserving strict statistical boundaries:
                </p>
                <ul>
                    <li><strong>Zero-Dismissal Integrity:</strong> Undefeated averages remain undefined (&mdash;) rather than coerced to zero.</li>
                    <li><strong>Ties-Aware Rankings:</strong> Leaderboards compute both shared <code>DENSE_RANK</code> and deterministic tie-breakers.</li>
                    <li><strong>Franchise Rebrand Continuity:</strong> Historical team names map cleanly to canonical franchise entities.</li>
                </ul>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

# ----------------------------------------------------------------------------
# Section 4: Technology Stack & Engineering Blueprint
# ----------------------------------------------------------------------------
st.markdown('<div class="section-label">Platform Architecture & Stack</div>', unsafe_allow_html=True)

t1, t2, t3, t4 = st.columns(4, gap="medium")
with t1:
    st.markdown(
        """
        <div class="editorial-card">
            <div class="editorial-eyebrow">Ingestion & ETL</div>
            <div class="editorial-h3">Python & Parquet</div>
            <div class="editorial-body">
                Deterministic archive parsing, schema validation, quarantine checks, and
                columnar Parquet & CSV warehouse exports.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with t2:
    st.markdown(
        """
        <div class="editorial-card">
            <div class="editorial-eyebrow">Relational Warehouse</div>
            <div class="editorial-h3">Oracle SQL & DuckDB</div>
            <div class="editorial-body">
                Kimball Star Schema DDL, SQL*Loader templates, MERGE upserts, analytical views,
                and local SQL parity verification.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with t3:
    st.markdown(
        """
        <div class="editorial-card">
            <div class="editorial-eyebrow">Enterprise BI</div>
            <div class="editorial-h3">Power BI & DAX</div>
            <div class="editorial-body">
                Semantic model project (.pbip), role-playing USERELATIONSHIP measures, custom
                corporate theme, and drill-through cards.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with t4:
    st.markdown(
        """
        <div class="editorial-card">
            <div class="editorial-eyebrow">Interactive Web UI</div>
            <div class="editorial-h3">Multi-Page Workspace</div>
            <div class="editorial-body">
                Top-bar navigation across Overview, Player Profile, Comparison, Leaderboards,
                and Data Audit, plus your personal monogram modal.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

# ----------------------------------------------------------------------------
# Section 5: Navigate the Workspace
# ----------------------------------------------------------------------------
st.markdown('<div class="section-label">Navigate the Workspace</div>', unsafe_allow_html=True)

g1, g2, g3 = st.columns(3, gap="medium")
with g1:
    st.markdown(
        """
        <div class="editorial-card">
            <div class="editorial-eyebrow">Macro Trends</div>
            <div class="editorial-h3">League Overview</div>
            <div class="editorial-body">
                Explore season-by-season scoring velocity, boundary percentages, and top batters
                and bowlers filtered by era, franchise, and match phase.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("Open Overview", key="home_go_overview", width="stretch"):
        st.switch_page("views/league_overview.py")

with g2:
    st.markdown(
        """
        <div class="editorial-card">
            <div class="editorial-eyebrow">Individual Scouting</div>
            <div class="editorial-h3">Player Profile & Comparison</div>
            <div class="editorial-body">
                Inspect full batting and bowling career cards, phase splits, dismissal patterns,
                venue records, or benchmark up to four players head-to-head.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("Open Player Profile", key="home_go_player", width="stretch"):
        st.switch_page("views/player_profile.py")

with g3:
    st.markdown(
        """
        <div class="editorial-card">
            <div class="editorial-eyebrow">Rankings & Trust</div>
            <div class="editorial-h3">Leaderboards & Data Audit</div>
            <div class="editorial-body">
                Review ties-aware Orange and Purple Cap standings alongside automated invariant
                checks and official IPL stat reconciliation.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("Open Leaderboards", key="home_go_rank", width="stretch"):
        st.switch_page("views/season_leaderboards.py")

# ----------------------------------------------------------------------------
# Section 6: Frequently Asked Questions
# ----------------------------------------------------------------------------
st.markdown('<div class="section-label">Frequently Asked Questions</div>', unsafe_allow_html=True)

with st.expander("Where does the underlying match telemetry come from?"):
    st.write(
        "All records are ingested from Cricsheet's official IPL CSV2 archive, "
        "including match metadata (`*_info.csv`), playing XI rosters, and canonical player/venue registry IDs."
    )

with st.expander("Why are Super Overs excluded from career and season totals?"):
    st.write(
        "Under official BCCI/IPL and MCC statistical conventions, runs scored and wickets taken in "
        "tie-breaking Super Overs do not count toward a player's official IPL batting or bowling career totals."
    )

with st.expander("How does CRICMETRIX verify calculated averages and strike rates?"):
    st.write(
        "Every build runs an automated DuckDB SQL parity check against the Python transformation layer "
        "and reconciles career totals for benchmark players against official IPL records inside the Data Audit view."
    )

with st.expander("How do I save my visitor details, photo, and scouting watchlist?"):
    st.write(
        "Click the circular person monogram in the top-right corner of the navbar to "
        "enter your name, upload a photo, pin players to your watchlist, and save."
    )

# ----------------------------------------------------------------------------
# Footer
# ----------------------------------------------------------------------------
st.markdown(
    """
    <div class="site-footer">
        <div><strong>CRICMETRIX</strong> &middot; Python &middot; Oracle SQL &middot; Power BI</div>
        <div>Use the top navigation bar to explore analytics or click the top-right monogram for your watchlist.</div>
    </div>
    """,
    unsafe_allow_html=True,
)
