"""Design system tokens and CSS styling for BriefReady (The Clarity Workspace)."""

import streamlit as st

COLORS = {
    "bg_primary": "#F7F5F0",
    "bg_surface": "#EFECE5",
    "bg_paper": "#FCFBF8",
    "text_primary": "#141821",
    "text_secondary": "#434A57",
    "text_muted": "#5C6370",
    "accent": "#1A4BFF",
    "accent_hover": "#1239CC",
    "accent_tint": "#EDF2FF",
    "border_subtle": "#D8D3C8",
    "border_strong": "#141821",
    "confirmed_text": "#14532D",
    "confirmed_bg": "#EEF9F1",
    "confirmed_border": "#15803D",
    "unclear_text": "#78350F",
    "unclear_bg": "#FDF5E7",
    "unclear_border": "#B45309",
    "missing_text": "#7F1D1D",
    "missing_bg": "#FDF0F0",
    "missing_border": "#B91C1C",
}


def get_global_css() -> str:
    """Return the complete editorial CSS stylesheet for BriefReady."""
    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600&family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;0,6..72,600;1,6..72,400&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

:root {{
    --br-bg: {COLORS["bg_primary"]};
    --br-surface: {COLORS["bg_surface"]};
    --br-paper: {COLORS["bg_paper"]};
    --br-ink: {COLORS["text_primary"]};
    --br-ink-secondary: {COLORS["text_secondary"]};
    --br-muted: {COLORS["text_muted"]};
    --br-accent: {COLORS["accent"]};
    --br-accent-hover: {COLORS["accent_hover"]};
    --br-accent-tint: {COLORS["accent_tint"]};
    --br-border: {COLORS["border_subtle"]};
    --br-border-strong: {COLORS["border_strong"]};
    --br-font-serif: 'Newsreader', Georgia, 'Times New Roman', serif;
    --br-font-sans: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    --br-font-mono: 'JetBrains Mono', Consolas, 'Courier New', monospace;
}}

/* Global app canvas & typography */
html, body, [data-testid="stAppViewContainer"], [data-testid="stApp"] {{
    background-color: var(--br-bg) !important;
    color: var(--br-ink) !important;
    font-family: var(--br-font-sans);
}}

[data-testid="stHeader"] {{
    background: transparent !important;
    height: 0.75rem;
}}

[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"] {{
    display: none !important;
}}

#MainMenu, footer {{
    visibility: hidden;
}}

.block-container {{
    max-width: 1180px !important;
    padding-top: 1.5rem !important;
    padding-bottom: 3.5rem !important;
    padding-left: clamp(1rem, 3vw, 2.5rem) !important;
    padding-right: clamp(1rem, 3vw, 2.5rem) !important;
}}

/* Masthead & Navigation */
.st-key-br_masthead {{
    border-bottom: 1.5px solid var(--br-border-strong);
    padding-bottom: 1.1rem;
    margin-bottom: 2rem;
}}

.br-wordmark-wrap {{
    display: flex;
    align-items: center;
    gap: 0.85rem;
    flex-wrap: wrap;
}}

.br-wordmark-title {{
    font-family: var(--br-font-serif);
    font-size: 1.55rem;
    font-weight: 600;
    letter-spacing: -0.02em;
    color: var(--br-ink);
    line-height: 1.1;
}}

.br-wordmark-tagline {{
    font-family: var(--br-font-sans);
    font-size: 0.85rem;
    color: var(--br-muted);
    letter-spacing: 0.01em;
    margin-top: 0.15rem;
}}

.br-proto-tag {{
    display: inline-block;
    font-family: var(--br-font-mono);
    font-size: 0.68rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--br-accent);
    background: var(--br-accent-tint);
    border: 1px solid var(--br-accent);
    padding: 0.14rem 0.45rem;
    border-radius: 2px;
    vertical-align: middle;
    margin-left: 0.45rem;
}}

/* Navigation & action buttons */
.stButton > button,
.stDownloadButton > button {{
    border-radius: 3px !important;
    font-family: var(--br-font-sans) !important;
    font-weight: 600 !important;
    font-size: 0.92rem !important;
    letter-spacing: 0.01em !important;
    padding: 0.52rem 1.1rem !important;
    min-height: 2.45rem !important;
    transition: background-color 0.15s ease, border-color 0.15s ease, color 0.15s ease !important;
    box-shadow: none !important;
}}

.stButton > button:focus-visible,
.stDownloadButton > button:focus-visible,
.stTextArea textarea:focus-visible,
.stTextInput input:focus-visible {{
    outline: 2px solid var(--br-accent) !important;
    outline-offset: 2px !important;
}}

.stButton > button[kind="primary"] {{
    background-color: var(--br-accent) !important;
    border: 1px solid var(--br-accent) !important;
    color: #FFFFFF !important;
}}

.stButton > button[kind="primary"]:hover {{
    background-color: var(--br-accent-hover) !important;
    border-color: var(--br-accent-hover) !important;
}}

.stButton > button[kind="secondary"],
.stDownloadButton > button {{
    background-color: var(--br-paper) !important;
    border: 1px solid var(--br-border) !important;
    color: var(--br-ink) !important;
}}

.stButton > button[kind="secondary"]:hover,
.stDownloadButton > button:hover {{
    background-color: var(--br-surface) !important;
    border-color: var(--br-border-strong) !important;
}}

.st-key-nav_overview_btn button,
.st-key-nav_create_btn button,
.st-key-nav_results_btn button {{
    min-height: 2.25rem !important;
    padding: 0.4rem 0.95rem !important;
    font-size: 0.87rem !important;
}}

/* Editorial typography */
.br-eyebrow {{
    font-family: var(--br-font-mono);
    font-size: 0.74rem;
    font-weight: 600;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--br-accent);
    margin-bottom: 0.65rem;
}}

.br-hero-title {{
    font-family: var(--br-font-serif);
    font-size: clamp(2.25rem, 4.4vw, 3.35rem);
    font-weight: 500;
    line-height: 1.08;
    letter-spacing: -0.025em;
    color: var(--br-ink);
    margin: 0 0 1.1rem 0;
}}

.br-page-title {{
    font-family: var(--br-font-serif);
    font-size: clamp(1.9rem, 3.5vw, 2.65rem);
    font-weight: 500;
    line-height: 1.12;
    letter-spacing: -0.02em;
    color: var(--br-ink);
    margin: 0 0 0.7rem 0;
}}

.br-lead {{
    font-family: var(--br-font-sans);
    font-size: 1.05rem;
    line-height: 1.62;
    color: var(--br-ink-secondary);
    max-width: 60ch;
    margin: 0 0 1.4rem 0;
}}

.br-section-header {{
    border-top: 1px solid var(--br-border);
    padding-top: 1.4rem;
    margin-top: 1.75rem;
    margin-bottom: 1rem;
}}

.br-section-title {{
    font-family: var(--br-font-serif);
    font-size: 1.48rem;
    font-weight: 500;
    letter-spacing: -0.015em;
    color: var(--br-ink);
    margin: 0;
}}

/* Clarity specimen & transformation motif */
.br-specimen-panel {{
    background: var(--br-paper);
    border: 1px solid var(--br-border);
    border-top: 3px solid var(--br-ink);
    padding: 1.35rem 1.35rem 1.2rem 1.35rem;
}}

.br-specimen-label {{
    font-family: var(--br-font-mono);
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--br-muted);
    margin-bottom: 0.85rem;
}}

.br-motif-box {{
    padding: 0.75rem 0 1rem 0;
    border-bottom: 1px solid var(--br-border);
    margin-bottom: 1rem;
}}

/* Status Visual Language: Confirmed / Unclear / Missing */
.br-status-row {{
    display: flex;
    flex-direction: column;
    gap: 0.65rem;
}}

.br-status-item {{
    padding: 0.65rem 0.85rem;
    border-radius: 2px;
    font-size: 0.88rem;
    line-height: 1.45;
}}

.br-status-confirmed {{
    background: {COLORS["confirmed_bg"]};
    border: 1px solid #C5E6CE;
    border-left: 3.5px solid {COLORS["confirmed_border"]};
    color: {COLORS["confirmed_text"]};
}}

.br-status-unclear {{
    background: {COLORS["unclear_bg"]};
    border: 1px solid #EED6AC;
    border-left: 3.5px dashed {COLORS["unclear_border"]};
    color: {COLORS["unclear_text"]};
}}

.br-status-missing {{
    background: {COLORS["missing_bg"]};
    border: 1px solid #EFC5C5;
    border-left: 3.5px dotted {COLORS["missing_border"]};
    color: {COLORS["missing_text"]};
}}

.br-status-badge {{
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    font-family: var(--br-font-mono);
    font-size: 0.73rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    margin-bottom: 0.2rem;
}}

.br-status-desc {{
    color: var(--br-ink-secondary);
    font-size: 0.86rem;
    margin: 0;
}}

/* Editorial process sequence (01 -> 04) */
.br-sequence-grid {{
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    border-top: 1px solid var(--br-border-strong);
    border-bottom: 1px solid var(--br-border);
}}

.br-sequence-step {{
    padding: 1.35rem 1.25rem 1.4rem 1.15rem;
    border-right: 1px solid var(--br-border);
}}

.br-sequence-step:first-child {{
    padding-left: 0;
}}

.br-sequence-step:last-child {{
    border-right: none;
    padding-right: 0;
}}

.br-step-index {{
    font-family: var(--br-font-mono);
    font-size: 0.8rem;
    font-weight: 600;
    color: var(--br-accent);
    letter-spacing: 0.08em;
    margin-bottom: 0.55rem;
}}

.br-step-title {{
    font-family: var(--br-font-serif);
    font-size: 1.18rem;
    font-weight: 500;
    color: var(--br-ink);
    margin: 0 0 0.45rem 0;
    line-height: 1.25;
}}

.br-step-body {{
    font-size: 0.9rem;
    line-height: 1.55;
    color: var(--br-ink-secondary);
    margin: 0.25rem 0 0 0;
}}

/* Signature capabilities index */
.br-cap-grid {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 1.25rem 2.25rem;
}}

.br-cap-item {{
    border-top: 1.5px solid var(--br-ink);
    padding-top: 0.9rem;
    padding-bottom: 0.35rem;
}}

.br-cap-tag {{
    font-family: var(--br-font-mono);
    font-size: 0.7rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--br-muted);
    margin-bottom: 0.3rem;
}}

.br-cap-name {{
    font-family: var(--br-font-serif);
    font-size: 1.24rem;
    font-weight: 500;
    color: var(--br-ink);
    margin: 0 0 0.35rem 0;
}}

.br-cap-desc {{
    font-size: 0.92rem;
    line-height: 1.55;
    color: var(--br-ink-secondary);
    margin: 0;
}}

/* Banners & Notices */
.br-notice-band {{
    background: var(--br-surface);
    border: 1px solid var(--br-border);
    border-left: 3px solid var(--br-accent);
    padding: 0.95rem 1.15rem;
    margin: 1rem 0;
}}

.br-notice-title {{
    font-family: var(--br-font-mono);
    font-size: 0.75rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--br-ink);
    margin: 0 0 0.35rem 0;
}}

.br-notice-body {{
    font-size: 0.9rem;
    line-height: 1.55;
    color: var(--br-ink-secondary);
    margin: 0;
}}

.br-proto-banner {{
    background: var(--br-surface);
    border: 1px solid var(--br-border);
    border-left: 3.5px solid {COLORS["unclear_border"]};
    padding: 0.95rem 1.15rem;
    margin: 0.75rem 0;
}}

.br-gemini-banner {{
    background: var(--br-accent-tint);
    border: 1px solid #C7D6FF;
    border-left: 3.5px solid var(--br-accent);
    padding: 0.95rem 1.15rem;
    margin: 0.75rem 0;
}}

/* Inputs & Form Labels */
.stTextArea label p,
.stTextInput label p,
.stSelectbox label p,
.stRadio label p {{
    font-family: var(--br-font-mono) !important;
    font-size: 0.76rem !important;
    font-weight: 600 !important;
    letter-spacing: 0.07em !important;
    text-transform: uppercase !important;
    color: var(--br-ink) !important;
}}

.stTextArea textarea,
.stTextInput input {{
    background-color: var(--br-paper) !important;
    color: var(--br-ink) !important;
    border: 1px solid var(--br-border) !important;
    border-radius: 3px !important;
    font-family: var(--br-font-sans) !important;
    font-size: 0.96rem !important;
    line-height: 1.6 !important;
}}

.stTextArea textarea {{
    padding: 0.9rem 1rem !important;
}}

.stTextArea textarea:focus,
.stTextInput input:focus {{
    border-color: var(--br-accent) !important;
    box-shadow: none !important;
}}

/* Selectbox / Multiselect contrast on warm neutral canvas */
[data-baseweb="select"] > div {{
    background-color: var(--br-paper) !important;
    border-color: var(--br-border) !important;
    color: var(--br-ink) !important;
}}

[data-baseweb="tag"] {{
    background-color: var(--br-accent-tint) !important;
    border: 1px solid var(--br-accent) !important;
    color: var(--br-ink) !important;
}}

.br-meta-counter {{
    font-family: var(--br-font-mono);
    font-size: 0.78rem;
    color: var(--br-muted);
    margin-top: 0.35rem;
    margin-bottom: 0.9rem;
}}

.br-guidance-panel {{
    background: var(--br-surface);
    border: 1px solid var(--br-border);
    padding: 1.25rem;
}}

.br-guidance-heading {{
    font-family: var(--br-font-serif);
    font-size: 1.18rem;
    font-weight: 500;
    color: var(--br-ink);
    margin: 0 0 0.65rem 0;
}}

.br-guidance-list {{
    margin: 0;
    padding-left: 1.15rem;
    color: var(--br-ink-secondary);
    font-size: 0.89rem;
    line-height: 1.6;
}}

.br-guidance-list li {{
    margin-bottom: 0.35rem;
}}

.br-feedback-box {{
    padding: 0.9rem 1.1rem;
    border-radius: 2px;
    margin: 0.9rem 0;
    font-size: 0.91rem;
    line-height: 1.55;
}}

.br-feedback-error {{
    background: {COLORS["missing_bg"]};
    border: 1px solid #EFC5C5;
    border-left: 3.5px solid {COLORS["missing_border"]};
    color: {COLORS["missing_text"]};
}}

.br-feedback-success {{
    background: {COLORS["confirmed_bg"]};
    border: 1px solid #C5E6CE;
    border-left: 3.5px solid {COLORS["confirmed_border"]};
    color: {COLORS["confirmed_text"]};
}}

.br-feedback-warning {{
    background: {COLORS["unclear_bg"]};
    border: 1px solid #EED6AC;
    border-left: 3.5px solid {COLORS["unclear_border"]};
    color: {COLORS["unclear_text"]};
}}

/* Summary KPI Strip */
.br-kpi-strip {{
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 0.75rem;
    margin: 0.9rem 0 1.25rem 0;
}}

.br-kpi-card {{
    background: var(--br-paper);
    border: 1px solid var(--br-border);
    padding: 0.75rem 0.9rem;
    border-radius: 3px;
}}

.br-kpi-num {{
    font-family: var(--br-font-serif);
    font-size: 1.65rem;
    font-weight: 600;
    color: var(--br-ink);
    line-height: 1.1;
}}

.br-kpi-label {{
    font-family: var(--br-font-mono);
    font-size: 0.7rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--br-muted);
    margin-top: 0.25rem;
}}

/* Side-by-side traceability panel & inline highlights */
.br-trace-source {{
    background: var(--br-paper);
    border: 1px solid var(--br-border);
    border-top: 3px solid var(--br-ink);
    padding: 1.15rem 1.2rem;
    font-family: var(--br-font-sans);
    font-size: 0.95rem;
    line-height: 1.78;
    color: var(--br-ink);
    white-space: pre-wrap;
    word-break: break-word;
}}

.br-legend-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 0.65rem;
    margin-bottom: 0.75rem;
    font-family: var(--br-font-mono);
    font-size: 0.72rem;
}}

.br-hl-confirmed {{
    background: {COLORS["confirmed_bg"]};
    color: {COLORS["confirmed_text"]};
    border-bottom: 2px solid {COLORS["confirmed_border"]};
    padding: 0.08rem 0.25rem;
    border-radius: 2px;
}}

.br-hl-unclear {{
    background: {COLORS["unclear_bg"]};
    color: {COLORS["unclear_text"]};
    border-bottom: 2px dashed {COLORS["unclear_border"]};
    padding: 0.08rem 0.25rem;
    border-radius: 2px;
}}

.br-hl-vague {{
    background: #FFF0DB;
    color: #7C2D12;
    border-bottom: 2px dotted #C2410C;
    padding: 0.08rem 0.25rem;
    border-radius: 2px;
}}

.br-hl-tag {{
    font-family: var(--br-font-mono);
    font-size: 0.64rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin-left: 0.3rem;
    padding: 0.02rem 0.28rem;
    border-radius: 2px;
    background: rgba(255, 255, 255, 0.75);
    border: 1px solid currentColor;
    vertical-align: baseline;
}}

.br-captured-quote {{
    background: var(--br-paper);
    border: 1px solid var(--br-border);
    border-left: 3px solid var(--br-accent);
    padding: 0.9rem 1.05rem;
    margin-top: 0.85rem;
    font-family: var(--br-font-sans);
    font-size: 0.93rem;
    line-height: 1.6;
    color: var(--br-ink);
    white-space: pre-wrap;
    word-break: break-word;
}}

.br-footer {{
    border-top: 1px solid var(--br-border);
    margin-top: 3rem;
    padding-top: 1rem;
    font-family: var(--br-font-mono);
    font-size: 0.74rem;
    color: var(--br-muted);
    display: flex;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 0.5rem;
}}

/* Analysis results cards & evidence quotes */
.br-result-count {{
    font-family: var(--br-font-mono);
    font-size: 0.78rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--br-accent);
    margin: 1rem 0 0.5rem 0;
    border-top: 1px solid var(--br-border);
    padding-top: 0.6rem;
}}

.br-empty-line {{
    font-size: 0.9rem;
    color: var(--br-muted);
    line-height: 1.6;
    margin: 0.4rem 0;
}}

.br-result-card {{
    background: var(--br-paper);
    border: 1px solid var(--br-border);
    border-radius: 3px;
    padding: 0.85rem 1rem;
    margin: 0.5rem 0;
    page-break-inside: avoid;
}}

.br-result-meta {{
    font-family: var(--br-font-mono);
    font-size: 0.73rem;
    color: var(--br-muted);
    margin: 0.35rem 0 0.25rem 0;
    line-height: 1.45;
}}

.br-ver-pill {{
    display: inline-block;
    font-family: var(--br-font-mono);
    font-size: 0.67rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    padding: 0.08rem 0.4rem;
    border-radius: 2px;
    margin-left: 0.4rem;
}}

.br-ver-verified {{
    background: {COLORS["confirmed_bg"]};
    color: {COLORS["confirmed_text"]};
    border: 1px solid #C5E6CE;
}}

.br-ver-downgraded {{
    background: {COLORS["unclear_bg"]};
    color: {COLORS["unclear_text"]};
    border: 1px solid #EED6AC;
}}

.br-ver-unverified {{
    background: {COLORS["missing_bg"]};
    color: {COLORS["missing_text"]};
    border: 1px solid #EFC5C5;
}}

.br-quote-label {{
    font-family: var(--br-font-mono);
    font-size: 0.7rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--br-accent);
    margin: 0.5rem 0 0.2rem 0;
}}

.br-quote {{
    font-family: var(--br-font-serif);
    font-size: 0.95rem;
    font-style: italic;
    color: var(--br-ink-secondary);
    border-left: 2.5px solid var(--br-border);
    padding: 0.1rem 0 0.1rem 0.75rem;
    margin: 0.2rem 0 0.45rem 0;
    line-height: 1.55;
}}

.br-result-term {{
    font-family: var(--br-font-serif);
    font-size: 1.06rem;
    font-weight: 600;
    color: var(--br-ink);
    margin: 0 0 0.3rem 0;
}}

.br-readout-grid {{
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 1rem;
    border: 1px solid var(--br-border);
    background: var(--br-paper);
    padding: 1rem;
    margin: 1rem 0;
}}

.br-question-text {{
    font-size: 0.95rem;
    line-height: 1.6;
    color: var(--br-ink);
    margin: 0.35rem 0 0.5rem 0;
}}

.br-priority {{
    display: inline-block;
    font-family: var(--br-font-mono);
    font-size: 0.7rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    padding: 0.12rem 0.5rem;
    border-radius: 2px;
}}

.br-priority-high {{
    background: #FDF0F0;
    color: #7F1D1D;
    border: 1px solid #EFC5C5;
}}

.br-priority-medium {{
    background: #FDF5E7;
    color: #78350F;
    border: 1px solid #EED6AC;
}}

.br-priority-low {{
    background: #EEF9F1;
    color: #14532D;
    border: 1px solid #C5E6CE;
}}

/* Streamlit Tabs styling */
.stTabs [data-baseweb="tab-list"] {{
    gap: 0.4rem;
    border-bottom: 1px solid var(--br-border);
}}

.stTabs [data-baseweb="tab"] {{
    font-family: var(--br-font-mono);
    font-size: 0.76rem;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--br-ink-secondary);
    padding: 0.55rem 0.85rem;
}}

.stTabs [aria-selected="true"] {{
    color: var(--br-accent) !important;
}}

/* Responsive breakpoints */
@media (max-width: 900px) {{
    .br-sequence-grid {{
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }}
    .br-sequence-step {{
        border-right: none;
        border-bottom: 1px solid var(--br-border);
        padding: 1.1rem 0;
    }}
    .br-sequence-step:last-child {{
        border-bottom: none;
    }}
    .br-kpi-strip {{
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }}
    .br-readout-grid {{
        grid-template-columns: 1fr;
    }}
}}

@media (max-width: 680px) {{
    .br-sequence-grid,
    .br-cap-grid,
    .br-kpi-strip {{
        grid-template-columns: 1fr;
    }}
}}

@media (prefers-reduced-motion: reduce) {{
    * {{
        transition: none !important;
    }}
}}
</style>
"""


def inject_styles() -> None:
    """Inject the BriefReady Clarity Workspace CSS into the Streamlit page."""
    st.markdown(get_global_css(), unsafe_allow_html=True)
