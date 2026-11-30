"""Editorial typography, top website navbar styling, circular monogram, and Plotly helpers."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

NAVY = "#0F2744"
NAVY_SOFT = "#1E3A5F"
AMBER = "#B45309"
TEAL = "#0F766E"
SLATE_900 = "#0F172A"
SLATE_700 = "#334155"
SLATE_600 = "#475569"
SLATE_400 = "#94A3B8"
BORDER = "#E2E8F0"
BORDER_STRONG = "#CBD5E1"
BG_PAPER = "#F8FAFC"
WHITE = "#FFFFFF"

PALETTE = [NAVY, AMBER, TEAL, "#475569", "#1D4ED8", "#9F1239"]


def inject_editorial_css(
    visitor_photo_b64: str | None = None,
    has_initials: bool = False,
    profile_active: bool = False,
) -> None:
    """Apply clean website-grade styling with real container navbar and circular monogram."""
    if visitor_photo_b64:
        monogram_bg = (
            f'background-image: url("data:image/png;base64,{visitor_photo_b64}") !important;'
            "background-size: cover !important;"
            "background-position: center !important;"
            "color: transparent !important;"
        )
    elif has_initials:
        monogram_bg = (
            f"background-color: {NAVY} !important;"
            f"color: {WHITE} !important;"
        )
    else:
        svg_uri = (
            "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='20' height='20' "
            "viewBox='0 0 24 24' fill='none' stroke='%230F2744' stroke-width='2' "
            "stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M20 21v-2a4 4 0 0 0-4-4H8"
            "a4 4 0 0 0-4 4v2'/%3E%3Ccircle cx='12' cy='7' r='4'/%3E%3C/svg%3E"
        )
        monogram_bg = (
            f'background-image: url("{svg_uri}") !important;'
            "background-repeat: no-repeat !important;"
            "background-position: center !important;"
            "background-size: 20px 20px !important;"
            "background-color: #EEF2F6 !important;"
            "color: transparent !important;"
        )

    active_ring = (
        "box-shadow: 0 0 0 3px rgba(180, 83, 9, 0.35) !important; border-color: #B45309 !important;"
        if profile_active
        else ""
    )

    st.markdown(
        f"""
        <style>
            html {{
                scroll-behavior: smooth;
            }}

            /* Hide Streamlit's default header, Deploy button, three-dots menu & sidebar completely */
            header[data-testid="stHeader"],
            [data-testid="stToolbar"],
            #MainMenu,
            section[data-testid="stSidebar"],
            button[data-testid="stSidebarCollapseButton"],
            div[data-testid="collapsedControl"] {{
                display: none !important;
            }}

            .stApp {{
                background-color: {BG_PAPER};
                color: {SLATE_900};
            }}

            .block-container {{
                padding-top: 1.05rem !important;
                padding-bottom: 3.5rem !important;
                padding-left: 1.75rem !important;
                padding-right: 1.75rem !important;
                max-width: 1340px;
            }}

            h1, h2, h3 {{
                color: {NAVY};
                font-weight: 600;
                letter-spacing: -0.02em;
            }}

            /* Real container navbar */
            .st-key-top_navbar {{
                background: {WHITE};
                border: 1px solid {BORDER};
                border-radius: 10px;
                padding: 0.7rem 1.25rem;
                margin-bottom: 1.65rem;
                box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
            }}

            /* Real container filter & preference cards */
            .st-key-filter_bar,
            .st-key-prefs_card {{
                background: {WHITE};
                border: 1px solid {BORDER};
                border-radius: 10px;
                padding: 1rem 1.25rem 0.75rem 1.25rem;
                margin-bottom: 1.35rem;
            }}

            .brand-name {{
                font-size: 1.68rem;
                font-weight: 900;
                letter-spacing: 0.06em;
                color: {NAVY};
                display: inline-block;
                line-height: 1.05;
                white-space: nowrap;
            }}

            /* Navbar tab buttons (excluding circular monogram) */
            .st-key-top_navbar div[data-testid="stHorizontalBlock"] .stButton button[kind="secondary"] {{
                background: transparent;
                border: 1px solid transparent;
                color: {SLATE_700};
                font-weight: 600;
                font-size: 1.02rem;
                padding: 0.48rem 0.65rem;
                border-radius: 6px;
                white-space: nowrap;
                transition: background-color 0.15s ease, color 0.15s ease;
            }}
            .st-key-top_navbar div[data-testid="stHorizontalBlock"] .stButton button[kind="secondary"]:hover {{
                background: #F1F5F9;
                color: {NAVY};
                border-color: transparent;
            }}
            .st-key-top_navbar div[data-testid="stHorizontalBlock"] .stButton button[kind="primary"] {{
                background: {NAVY};
                border: 1px solid {NAVY};
                color: {WHITE};
                font-weight: 700;
                font-size: 1.02rem;
                padding: 0.48rem 0.75rem;
                border-radius: 6px;
                white-space: nowrap;
            }}

            /* Circular clickable person monogram button in top-right corner */
            .st-key-top_navbar .st-key-monogram_trigger {{
                display: flex;
                justify-content: flex-end;
            }}
            .st-key-top_navbar .st-key-monogram_trigger button {{
                width: 40px !important;
                height: 40px !important;
                min-height: 40px !important;
                padding: 0 !important;
                border-radius: 50% !important;
                border: 1.5px solid {NAVY} !important;
                font-weight: 700 !important;
                font-size: 0.86rem !important;
                line-height: 1 !important;
                display: inline-flex !important;
                align-items: center !important;
                justify-content: center !important;
                overflow: hidden !important;
                cursor: pointer !important;
                {monogram_bg}
                {active_ring}
            }}
            .st-key-top_navbar .st-key-monogram_trigger button:hover {{
                box-shadow: 0 0 0 3px rgba(15, 39, 68, 0.14) !important;
            }}

            /* Circular avatar inside the Profile page */
            .profile-avatar-lg {{
                width: 156px;
                height: 156px;
                border-radius: 50%;
                object-fit: cover;
                border: 2px solid {BORDER_STRONG};
                display: block;
                margin: 0 auto;
            }}
            .profile-avatar-placeholder {{
                width: 156px;
                height: 156px;
                border-radius: 50%;
                background: #EEF2F6;
                border: 2px dashed {BORDER_STRONG};
                color: {NAVY};
                display: flex;
                align-items: center;
                justify-content: center;
                margin: 0 auto;
                font-size: 2rem;
                font-weight: 700;
            }}

            /* Rounded editorial images */
            div[data-testid="stImage"] img {{
                border-radius: 10px;
                border: 1px solid {BORDER};
                object-fit: cover;
            }}

            .hero-kicker {{
                font-size: 0.78rem;
                font-weight: 700;
                text-transform: uppercase;
                letter-spacing: 0.1em;
                color: {AMBER};
                margin-bottom: 0.55rem;
            }}

            .hero-title {{
                font-size: 2.2rem;
                font-weight: 700;
                color: {NAVY};
                line-height: 1.18;
                margin: 0 0 0.75rem 0;
            }}

            .hero-lead {{
                font-size: 1.04rem;
                color: {SLATE_600};
                line-height: 1.65;
                margin: 0;
            }}

            .editorial-card {{
                background: {WHITE};
                border: 1px solid {BORDER};
                border-radius: 10px;
                padding: 1.45rem 1.55rem;
                height: 100%;
                margin-bottom: 0.85rem;
            }}
            .editorial-eyebrow {{
                font-size: 0.68rem;
                font-weight: 700;
                text-transform: uppercase;
                letter-spacing: 0.08em;
                color: {TEAL};
                margin-bottom: 0.4rem;
            }}
            .editorial-h3 {{
                font-size: 1.14rem;
                font-weight: 700;
                color: {NAVY};
                margin-bottom: 0.45rem;
            }}
            .editorial-body {{
                font-size: 0.92rem;
                color: {SLATE_600};
                line-height: 1.6;
            }}

            .exec-header {{
                border-bottom: 1px solid {BORDER_STRONG};
                padding-bottom: 0.85rem;
                margin-bottom: 1.5rem;
            }}

            .exec-kicker {{
                font-size: 0.72rem;
                font-weight: 700;
                text-transform: uppercase;
                letter-spacing: 0.09em;
                color: {AMBER};
                margin-bottom: 0.25rem;
            }}

            .exec-title {{
                font-size: 1.7rem;
                font-weight: 700;
                color: {NAVY};
                margin: 0;
                line-height: 1.22;
            }}

            .exec-subtitle {{
                font-size: 0.92rem;
                color: {SLATE_600};
                margin-top: 0.3rem;
            }}

            .kpi-card {{
                background: {WHITE};
                border: 1px solid {BORDER};
                border-top: 3px solid {NAVY};
                border-radius: 8px;
                padding: 1.05rem 1.2rem;
                font-variant-numeric: tabular-nums;
            }}
            .kpi-card.amber {{
                border-top-color: {AMBER};
            }}
            .kpi-card.teal {{
                border-top-color: {TEAL};
            }}

            .kpi-label {{
                font-size: 0.70rem;
                font-weight: 600;
                text-transform: uppercase;
                letter-spacing: 0.07em;
                color: {SLATE_600};
                margin-bottom: 0.35rem;
            }}

            .kpi-value {{
                font-size: 1.6rem;
                font-weight: 700;
                color: {SLATE_900};
                line-height: 1.15;
                font-variant-numeric: tabular-nums;
            }}

            .kpi-note {{
                font-size: 0.76rem;
                color: {SLATE_600};
                margin-top: 0.3rem;
            }}

            .section-label {{
                font-size: 0.78rem;
                font-weight: 700;
                text-transform: uppercase;
                letter-spacing: 0.07em;
                color: {NAVY};
                border-bottom: 1px solid {BORDER};
                padding-bottom: 0.45rem;
                margin-top: 1.8rem;
                margin-bottom: 1rem;
            }}

            .site-footer {{
                margin-top: 3rem;
                padding-top: 1.4rem;
                border-top: 1px solid {BORDER_STRONG};
                color: {SLATE_600};
                font-size: 0.84rem;
                display: flex;
                justify-content: space-between;
                flex-wrap: wrap;
                gap: 0.75rem;
            }}

            div[data-testid="stDataFrame"] {{
                border: 1px solid {BORDER};
                border-radius: 8px;
                background: {WHITE};
            }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(kicker: str, title: str, subtitle: str) -> None:
    """Render a consistent institutional page header."""
    st.markdown(
        f"""
        <div class="exec-header">
            <div class="exec-kicker">{kicker}</div>
            <h1 class="exec-title">{title}</h1>
            <div class="exec-subtitle">{subtitle}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, note: str = "", accent: str = "navy") -> None:
    """Render a single tabular-numeral KPI card."""
    cls = "kpi-card" if accent == "navy" else f"kpi-card {accent}"
    note_html = f'<div class="kpi-note">{note}</div>' if note else ""
    st.markdown(
        f"""
        <div class="{cls}">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            {note_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def style_plotly_figure(fig: go.Figure, height: int = 360) -> go.Figure:
    """Apply clean, low-ink editorial styling to Plotly figures."""
    fig.update_layout(
        height=height,
        paper_bgcolor=WHITE,
        plot_bgcolor=WHITE,
        margin=dict(l=48, r=24, t=38, b=42),
        font=dict(family="Segoe UI, Inter, sans-serif", size=12, color=SLATE_900),
        title_font=dict(size=13, color=NAVY),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1.0,
            bgcolor="rgba(255,255,255,0)",
        ),
        xaxis=dict(
            showgrid=False,
            linecolor=BORDER_STRONG,
            tickfont=dict(color=SLATE_600),
        ),
        yaxis=dict(
            gridcolor="#F1F5F9",
            zerolinecolor=BORDER_STRONG,
            tickfont=dict(color=SLATE_600),
        ),
    )
    return fig
