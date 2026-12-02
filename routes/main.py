from flask import Blueprint, redirect, session, url_for

bp = Blueprint("main", __name__)


@bp.route("/")
def home():
    role = session.get("role")
    endpoint = {
        "student": "student.dashboard",
        "admin": "admin.dashboard",
        "superadmin": "admin.superadmin_dashboard",
    }.get(role, "auth.login")
    return redirect(url_for(endpoint))


@bp.route("/favicon.ico")
def favicon():
    """Browsers ask for this address by default; point them at the LCO logo."""
    return redirect(url_for("static", filename="img/favicon.ico"), code=301)
