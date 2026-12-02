from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from exceptions import BadCredentialsError, LCOError, LockedError
from services.security_service import IP_MAX_FAILS, SECURITY_QUESTIONS, pretty_wait
from .helpers import guard, service

bp = Blueprint("auth", __name__)


def _ip():
    return request.remote_addr or "unknown"


def _lock(*keys):
    seconds = guard().wait(*keys)
    return {"lock_seconds": seconds, "lock_text": pretty_wait(seconds)}


def _home_for(role):
    return {
        "student": "student.dashboard",
        "admin": "admin.dashboard",
        "superadmin": "admin.superadmin_dashboard",
    }.get(role, "auth.login")


@bp.route("/login", methods=["GET", "POST"])
def login():
    """Single sign-in entry point for every account role."""
    g, ip_key = guard(), f"ip:{_ip()}"
    login_id = request.form.get("email", "").strip().lower() if request.method == "POST" else ""
    acct_key = f"login:{login_id}"

    if request.method == "POST":
        try:
            g.check(acct_key, ip_key)
            user = service().login(login_id, request.form.get("password", ""))
            g.succeed(acct_key)
            session.clear()
            session.permanent = True
            session.update(uid=user.id, name=user.name, role=user.role)
            return redirect(url_for(_home_for(user.role)))
        except LockedError:
            pass
        except BadCredentialsError:
            g.fail(acct_key)
            g.fail(ip_key, IP_MAX_FAILS)
            if not g.wait(acct_key, ip_key):
                flash(
                    f"Wrong ID or password. {g.attempts_left(acct_key)} attempt(s) left before a lock.",
                    "error",
                )
        except LCOError as error:
            flash(str(error), "error")

    keys = (acct_key, ip_key) if login_id else (ip_key,)
    return render_template("login.html", form=request.form, **_lock(*keys))


@bp.route("/admin/login", methods=["GET", "POST"])
def legacy_admin_login():
    """Compatibility route: old staff-login links now lead to the unified form."""
    return redirect(url_for("auth.login"))


@bp.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        f = request.form
        try:
            service().register_student(
                f.get("student_id", ""), f.get("name", ""), f.get("email", ""),
                f.get("section", ""), f.get("password", ""), f.get("confirm", ""),
                f.get("security_question", ""), f.get("security_answer", ""),
            )
            flash("Account created. You can log in with your student ID or school email.", "ok")
            return redirect(url_for("auth.login"))
        except LCOError as error:
            flash(str(error), "error")
    return render_template("signup.html", form=request.form, questions=SECURITY_QUESTIONS)


@bp.route("/forgot-password", methods=["GET", "POST"])
def forgot():
    """Student account recovery; staff passwords remain managed by the superadmin."""
    g, ip_key = guard(), f"ip:{_ip()}"
    posting = request.method == "POST"
    student_id = request.form.get("student_id", "").strip().lower() if posting else ""
    key = f"reset:{student_id}"
    if posting:
        f = request.form
        try:
            g.check(key, ip_key)
            service().reset_password(
                f.get("student_id", ""), f.get("email", ""), f.get("security_question", ""),
                f.get("security_answer", ""), f.get("new_password", ""), f.get("confirm", ""),
            )
            g.succeed(key)
            flash("Password updated. You can log in with your new password.", "ok")
            return redirect(url_for("auth.login"))
        except LockedError:
            pass
        except BadCredentialsError:
            g.fail(key)
            g.fail(ip_key, IP_MAX_FAILS)
            if not g.wait(key, ip_key):
                flash(
                    f"Those details don't match our records. {g.attempts_left(key)} attempt(s) left before a lock.",
                    "error",
                )
        except LCOError as error:
            flash(str(error), "error")
    keys = (key, ip_key) if student_id else (ip_key,)
    return render_template("forgot.html", form=request.form, questions=SECURITY_QUESTIONS, **_lock(*keys))


@bp.route("/change-password", methods=["GET", "POST"])
def change_password():
    """Change the password for the currently signed-in student or staff account."""
    uid, role = session.get("uid"), session.get("role")
    if not uid or role not in ("student", "admin", "superadmin"):
        return redirect(url_for("auth.login"))

    if request.method == "POST":
        try:
            service().change_password(
                uid,
                request.form.get("current_password", ""),
                request.form.get("new_password", ""),
                request.form.get("confirm_password", ""),
            )
            flash("Your password has been changed successfully.", "ok")
            return redirect(url_for(_home_for(role)))
        except LCOError as error:
            flash(str(error), "error")

    return render_template("change_password.html", form=request.form)


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
