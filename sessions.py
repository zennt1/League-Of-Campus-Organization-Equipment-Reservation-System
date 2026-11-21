"""Separate login cookies for students and staff, so both can be open in one browser."""
from flask import has_request_context, request
from flask.sessions import SecureCookieSessionInterface


class RoleSessionInterface(SecureCookieSessionInterface):
    def get_cookie_name(self, app):
        if has_request_context() and request.path.startswith("/admin"):
            return "lco_admin_session"
        return "lco_student_session"
