"""Tab-scoped signed-cookie sessions for independent accounts in one browser.

Each browser tab receives a non-secret random tab identifier in its URL. The
identifier selects a distinct Flask session cookie; authentication data remains
inside Flask's normal signed, HttpOnly session cookie.
"""
import re

from flask import has_request_context, request
from flask.sessions import SecureCookieSessionInterface

_TAB_ID = re.compile(r"^[a-f0-9]{32}$")


def current_tab_id():
    if not has_request_context():
        return None
    value = request.args.get("tab_id", "")
    return value if _TAB_ID.fullmatch(value) else None


class TabSessionInterface(SecureCookieSessionInterface):
    """Use one independent cookie jar entry per browser-tab identifier."""

    def get_cookie_name(self, app):
        tab_id = current_tab_id()
        return f"lco_tab_{tab_id}" if tab_id else "session"
