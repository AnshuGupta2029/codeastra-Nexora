"""Configuration and environment helpers for BriefReady.

Reads optional Gemini API credentials from environment variables or Streamlit
secrets without logging, caching, or hardcoding secrets in source code.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Final

from dotenv import load_dotenv

# Load local .env if present (never overrides already-set environment variables).
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=_PROJECT_ROOT / ".env", override=False)

MAX_REQUEST_LENGTH: Final[int] = 15_000
DEFAULT_GEMINI_MODEL: Final[str] = "gemini-4-hydrogen"
SUPPORTED_GEMINI_MODELS: Final[tuple[str, ...]] = (
    "gemini-4-hydrogen",
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
)
GEMINI_TIMEOUT_SECONDS: Final[float] = 30.0
GEMINI_MAX_RETRIES: Final[int] = 2


def _read_streamlit_secret(key: str) -> str | None:
    """Safely read a secret from Streamlit st.secrets when running in Streamlit."""
    try:
        import streamlit as st  # Local import avoids hard Streamlit dependency in CLI/tests.

        if hasattr(st, "secrets") and key in st.secrets:
            value = st.secrets[key]
            if isinstance(value, str) and value.strip():
                return value.strip()
    except Exception:
        # Outside a Streamlit runtime or when secrets.toml does not exist.
        return None
    return None


def get_gemini_api_key() -> str | None:
    """Return the configured Gemini API key from env or Streamlit secrets, or None."""
    env_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if env_key:
        return env_key

    google_key = os.environ.get("GOOGLE_API_KEY", "").strip()
    if google_key:
        return google_key

    secret_key = _read_streamlit_secret("GEMINI_API_KEY")
    if secret_key:
        return secret_key

    return _read_streamlit_secret("GOOGLE_API_KEY")


def has_gemini_api_key() -> bool:
    """Return True when a non-empty Gemini API key is available."""
    return get_gemini_api_key() is not None


def get_configured_model() -> str:
    """Return the configured Gemini model identifier, falling back to the default."""
    env_model = os.environ.get("GEMINI_MODEL", "").strip()
    if env_model:
        return env_model

    secret_model = _read_streamlit_secret("GEMINI_MODEL")
    if secret_model:
        return secret_model

    return DEFAULT_GEMINI_MODEL
