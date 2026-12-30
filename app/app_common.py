"""Small Streamlit helpers shared by the pages."""

import uuid

import streamlit as st

from app_storage import get_auth, get_storage

LOCAL_SALT = "local-test-only"  # used only when no Supabase is configured (nothing is saved then)


def secrets() -> dict:
    """Streamlit secrets as a plain dict ({} if there is no secrets file)."""
    try:
        return st.secrets.to_dict()
    except Exception:
        return {}


def storage():
    return get_storage(secrets())


def auth():
    """Accounts: Supabase Auth when Supabase is set up, otherwise in-memory test accounts."""
    return get_auth(secrets())


def privacy_salt() -> str | None:
    """Secret ingredient for tester codes. Required when data is saved permanently."""
    salt = secrets().get("privacy", {}).get("salt")
    if salt:
        return salt
    return None if storage().saves_permanently else LOCAL_SALT


def session_id() -> str:
    """A random id for this browser visit (not linked to a person until they sign in)."""
    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())
    return st.session_state.session_id


def save(table: str, row: dict) -> bool:
    """Add one row to the database. Shows a friendly message (never the technical error) if it fails."""
    try:
        storage().insert(table, row | {"session_id": session_id()})
        return True
    except Exception:
        st.error("Sorry, we couldn't save that just now. Please try again in a minute.")
        return False


def tester() -> dict:
    """The signed-in tester (the router only runs public pages after sign-in)."""
    return st.session_state.tester
