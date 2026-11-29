"""Urban Air Quality Assistant — Streamlit Application Entrypoint."""

import os

import requests
import streamlit as st
from dotenv import load_dotenv
from streamlit.errors import StreamlitSecretNotFoundError

from services.aqi_service import AirQualitySnapshot, fetch_air_quality
from services.genai_service import (
    AirQualityActionPlan,
    generate_action_plan,
    translate_action_plan,
)
from ui.components import (
    UserProfile,
    render_checklist_section,
    render_dashboard_tabs,
    render_live_snapshot,
    render_sidebar,
)
from utils.security import escape_for_display, sanitize_city_name, sanitize_error_message

CACHE_TTL_SECONDS = 600


def _load_secrets() -> None:
    """Load environment variables and Streamlit secrets without import-time side effects."""
    load_dotenv()
    if os.getenv("GEMINI_API_KEY"):
        return
    try:
        if "GEMINI_API_KEY" in st.secrets:
            os.environ["GEMINI_API_KEY"] = st.secrets["GEMINI_API_KEY"]
    except (
        StreamlitSecretNotFoundError,
        FileNotFoundError,
        KeyError,
        RuntimeError,
        PermissionError,
    ):
        pass


def configure_page() -> None:
    """Configure Streamlit page metadata, secrets, and clean high-contrast layout."""
    _load_secrets()
    st.set_page_config(page_title="Urban Air Quality Assistant", page_icon="🌿", layout="wide")
    st.markdown("<style>.block-container { padding-top: 1.5rem; }</style>", unsafe_allow_html=True)


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def cached_air_quality(city: str) -> AirQualitySnapshot:
    """Cache live air quality lookups to reduce redundant API requests."""
    return fetch_air_quality(city)


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def cached_action_plan(snapshot: AirQualitySnapshot, profile: UserProfile) -> AirQualityActionPlan:
    """Cache generated Gemini action plans for identical household inputs."""
    return generate_action_plan(
        snapshot=snapshot,
        household_group=profile.household_group,
        commute_mode=profile.commute_mode,
        home_setup=profile.home_setup,
        custom_notes=profile.custom_notes,
    )


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def cached_translated_report(report_md: str, language: str) -> str:
    """Cache translated family checklists."""
    return translate_action_plan(report_md, language)


def main() -> None:
    """Render the Urban Air Quality Assistant interface."""
    configure_page()
    st.title("Urban Air Quality Assistant")
    st.caption(
        "Turn live local winter smog data into personalized low-emission routines, "
        "indoor air hacks, and quantified impact."
    )
    profile = render_sidebar()
    if not profile.generate_btn and "last_snapshot" not in st.session_state:
        st.info(
            "Configure your city and household profile in the sidebar, then click "
            "**Generate Personalized Action Plan**."
        )
        return

    try:
        clean_city = sanitize_city_name(profile.city_input)
        with st.spinner("Fetching live pollutant readings and generating tailored smog plan..."):
            snapshot = cached_air_quality(clean_city)
            plan = cached_action_plan(snapshot=snapshot, profile=profile)
            st.session_state["last_snapshot"] = snapshot
            st.session_state["last_plan"] = plan
    except (ValueError, requests.RequestException, RuntimeError) as exc:
        st.error(escape_for_display(sanitize_error_message(exc)))
        return

    render_live_snapshot(st.session_state["last_snapshot"], st.session_state["last_plan"])
    render_dashboard_tabs(st.session_state["last_snapshot"], st.session_state["last_plan"])
    render_checklist_section(
        st.session_state["last_snapshot"],
        st.session_state["last_plan"],
        cached_translated_report,
    )


if __name__ == "__main__":
    main()
