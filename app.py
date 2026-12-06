"""Streamlit entry point for BriefReady (The Clarity Workspace)."""

import streamlit as st

from ui.analysis_view import render_analysis_results_page
from ui.components import render_footer, render_navigation
from ui.create_brief_page import render_create_brief_page
from ui.overview_page import render_overview_page
from ui.state import (
    KEY_CURRENT_PAGE,
    PAGE_ANALYSIS_RESULTS,
    PAGE_CREATE_BRIEF,
    init_session_state,
)
from ui.styles import inject_styles


def main() -> None:
    """Configure and render the BriefReady application shell."""
    st.set_page_config(
        page_title="BriefReady — The Clarity Workspace",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    inject_styles()
    init_session_state()
    render_navigation()

    current_page = st.session_state.get(KEY_CURRENT_PAGE)
    if current_page == PAGE_CREATE_BRIEF:
        render_create_brief_page()
    elif current_page == PAGE_ANALYSIS_RESULTS:
        render_analysis_results_page()
    else:
        render_overview_page()

    render_footer()


if __name__ == "__main__":
    main()
