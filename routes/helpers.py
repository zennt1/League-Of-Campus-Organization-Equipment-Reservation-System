"""Small helpers shared by every route file."""
from functools import wraps
from flask import current_app, flash, redirect, request, session, url_for
from exceptions import LCOError


def service():
    return current_app.config["SERVICE"]


HOLD_PAGES = {"student.hold", "student.appointment", "auth.logout"}


def guard():
    return current_app.config["GUARD"]


def penalties():
    return current_app.config["PENALTIES"]


def login_required(role):
    """Require the expected role and send unauthenticated visitors to the shared login page."""
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            current = session.get("role")
            if current == "superadmin" and role == "admin":
                return redirect(url_for("admin.superadmin_dashboard"))  # keep superadmin in the Control Center
            if current != role:
                return redirect(url_for("auth.login"))
            if role == "student" and request.endpoint not in HOLD_PAGES and service().on_hold(session["uid"]):
                return redirect(url_for("student.hold"))   # must settle at the office first
            return view(*args, **kwargs)
        return wrapper
    return decorator


def run_action(action, success_message, redirect_to):
    """Run a service call; show any app error as a message instead of crashing."""
    try:
        action()
        flash(success_message, "ok")
    except LCOError as error:
        flash(str(error), "error")
    target = redirect_to if redirect_to.startswith("/") else url_for(redirect_to)
    return redirect(target)
