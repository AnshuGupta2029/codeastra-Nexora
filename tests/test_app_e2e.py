"""End-to-end headless Streamlit tests using AppTest."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


def test_e2e_streamlit_journey_and_edit_persistence() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=20)
    at.run()
    assert not at.exception

    # Navigate to Create Brief from Overview CTA
    at.button(key="hero_create_brief_cta").click().run()
    assert not at.exception
    assert at.session_state["current_page"] == "Create Brief"

    # Empty submission shows error feedback and stays on Create Brief
    at.button(key="capture_request_btn").click().run()
    assert at.session_state["current_page"] == "Create Brief"
    assert at.session_state["capture_feedback"]["type"] == "error"

    # Insert sample request and analyze in rules-based mode
    at.button(key="insert_sample_btn").click().run()
    assert "modern website" in at.session_state["request_draft"]

    at.radio(key="analysis_mode_preference").set_value("rules_based").run()
    at.button(key="capture_request_btn").click().run()
    assert not at.exception
    assert at.session_state["current_page"] == "Analysis Results"
    assert at.session_state["analysis_result"]["is_valid"] is True

    # Edit brief title and mark first deliverable complete; verify persistence across rerun
    at.text_input(key="brief_edit_project_title").set_value("Nexora Client Portal").run()
    first_deliv_id = at.session_state["analysis_result"]["brief"]["deliverables"][0]["id"]
    at.checkbox(key=f"brief_edit_done_{first_deliv_id}").set_value(True).run()

    # Switch page to Overview and back to Analysis Results; edits must remain intact
    at.button(key="nav_overview_btn").click().run()
    at.button(key="nav_results_btn").click().run()
    assert at.session_state["brief_edit_project_title"] == "Nexora Client Portal"
    assert at.session_state[f"brief_edit_done_{first_deliv_id}"] is True

    # Clear session and return to Create Brief
    at.button(key="analyze_another_btn").click().run()
    assert at.session_state["current_page"] == "Create Brief"
    assert at.session_state["analysis_result"] is None
    assert at.session_state["request_draft"] == ""
