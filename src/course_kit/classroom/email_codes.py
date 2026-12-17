"""Optional Supabase email codes for pre-existing accounts, scoped to a Streamlit session."""

import json
import re
from dataclasses import dataclass, field
from http.client import HTTPException, HTTPSConnection

import streamlit as st

from .service import Identity


class LoginError(Exception):
    """Do not surface raw provider responses or credentials."""


@dataclass(frozen=True)
class EmailCodes:
    project: str
    key: str = field(repr=False)

    def __post_init__(self):
        if not re.fullmatch(r"[a-z0-9]{20}", self.project) or not re.fullmatch(r"sb_publishable_[\w-]+", self.key):
            raise ValueError("Check Supabase project reference and publishable key.")

    @property
    def issuer(self):
        return f"https://{self.project}.supabase.co/auth/v1"

    def request(self, route, payload=None, token=None):
        headers = {"apikey": self.key, "Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        conn = HTTPSConnection(f"{self.project}.supabase.co", timeout=8)
        try:
            body = json.dumps(payload) if payload is not None else None
            conn.request("GET" if route == "user" else "POST", "/auth/v1/" + route, body, headers)
            response = conn.getresponse()
            if not 200 <= response.status < 300:
                raise LoginError
            result = json.loads(response.read() or b"{}")
            if not isinstance(result, dict):
                raise LoginError
            return result
        except (OSError, HTTPException, ValueError):
            raise LoginError from None
        finally:
            conn.close()

    def viewer(self):
        token = st.session_state.get("_email_session")
        if not token:
            return None
        try:
            if token[0] == self.issuer:
                user = self.request("user", token=token[1])
                if user.get("email_confirmed_at") and user.get("email") and not user.get("is_anonymous"):
                    return Identity(self.issuer, user.get("id"))
        except (LoginError, ValueError):
            pass
        st.session_state.clear()
        st.session_state["_expired"] = True
        return None

    def login(self):
        if st.session_state.pop("_expired", False):
            st.sidebar.warning("Session unavailable. Sign in again.")
        email = st.session_state.get("_pending_email")
        with st.sidebar.form("email_login", clear_on_submit=True):
            if email:
                code = st.text_input("Email code", type="password")
                submit = st.form_submit_button("Verify code")
            else:
                address = st.text_input("Email address")
                submit = st.form_submit_button("Send code")
        if email and st.sidebar.button("Use another address or resend"):
            st.session_state.pop("_pending_email", None)
            st.rerun()
        if not submit:
            return
        try:
            if email:
                result = self.request("verify", {"type": "email", "email": email, "token": code.strip()})
                token = result.get("access_token")
                if not isinstance(token, str) or not token:
                    raise LoginError
                st.session_state.clear()
                st.session_state["_email_session"] = (self.issuer, token)
            else:
                address = address.strip()
                if not re.fullmatch(r"[^@\s]+@[^@\s]+", address):
                    raise LoginError
                self.request("otp", {"email": address, "create_user": False})
                st.session_state["_pending_email"] = address
            st.rerun()
        except LoginError:
            st.sidebar.error("Sign-in failed. Check your email and code or try again later.")

    def logout(self):
        session = st.session_state.get("_email_session")
        st.session_state.clear()
        if session and session[0] == self.issuer:
            try:
                self.request("logout?scope=local", token=session[1])
            except LoginError:
                pass  # Local credentials were discarded even if remote logout failed.
