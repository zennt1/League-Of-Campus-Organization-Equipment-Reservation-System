from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from exceptions import LCOError
from .helpers import service

bp = Blueprint("auth", __name__)


def _login(role, home):
    """Shared by the student and staff login pages."""
    if request.method == "POST":
        try:
            user = service().login(request.form["email"], request.form["password"], role)
            session.clear()
            session.permanent = True             # stays signed in (8 hours) until the Log out button is pressed
            session.update(uid=user.id, name=user.name, role=user.role)
            return redirect(url_for("admin.admins" if user.role == "superadmin" else home))
        except LCOError as error:
            flash(str(error), "error")
    return render_template("login.html", area=role)


@bp.route("/login", methods=["GET", "POST"])
def login():
    return _login("student", "student.dashboard")


@bp.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    return _login("admin", "admin.dashboard")


@bp.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        f = request.form
        try:
            service().register_student(f["student_id"], f["name"], f["email"], f["section"], f["password"], f["confirm"])
            flash("Account created. You can log in with your student ID or school email.", "ok")
            return redirect(url_for("auth.login"))
        except LCOError as error:
            flash(str(error), "error")
    return render_template("signup.html")


@bp.route("/logout", methods=["GET", "POST"])
def logout():
    """Only the Log out button (a POST) signs anyone out. Opening this address does nothing."""
    if request.method == "POST":
        session.clear()
        return redirect(url_for("auth.login"))
    return redirect(url_for("main.home"))


@bp.route("/admin/logout", methods=["GET", "POST"])
def admin_logout():
    if request.method == "POST":
        session.clear()
        return redirect(url_for("auth.admin_login"))
    return redirect(url_for("admin.dashboard"))
