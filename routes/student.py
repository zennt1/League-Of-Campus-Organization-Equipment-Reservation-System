
import os
from datetime import date
from uuid import uuid4
from .photo_uploads import save_profile_photo

from flask import (
    Blueprint, current_app, flash, jsonify, redirect, render_template,
    request, session, url_for
)
from werkzeug.utils import secure_filename

from services.security_service import SECURITY_QUESTIONS
from .helpers import login_required, run_action, service, penalties
from exceptions import LCOError

bp = Blueprint("student", __name__)
@bp.route("/hold")
@login_required("student")
def hold():
    user_id = session["uid"]

    return render_template(
        "client/hold.html",
        p=penalties().outstanding(user_id),
        appointment=service().next_appointment(user_id),
        times=service().time_slots(),
        today=date.today().isoformat(),
    )


@bp.post("/appointment")
@login_required("student")
def appointment():
    try:
        service().book_appointment(
            session["uid"],
            request.form.get("date", ""),
            request.form.get("time", ""),
        )

        flash(
            "Your appointment has been saved. Please visit the LCO office.",
            "ok",
        )

        session.clear()
        return redirect(url_for("auth.login"))

    except LCOError as error:
        flash(str(error), "error")
        return redirect(url_for("student.hold"))
    
@bp.route("/api/live")
@login_required("student")
def live():
    return jsonify(service().live(user_id=session["uid"]))

@bp.route("/dashboard")
@login_required("student")
def dashboard():
    mine = service().views(user_id=session["uid"])

    due = sorted(
        (
            r for r in mine
            if r["status"] == "borrowed" and not r["overdue"]
        ),
        key=lambda r: (
            r.get("return_by") or "9999-12-31",
            r.get("borrow_date") or "",
            r.get("id", 0),
        ),
    )[:2]

    return render_template(
        "client/dashboard.html",
        s=service().student_stats(session["uid"]),
        recent=mine[:3],
        due=due,
        tier=service().student_tier(session["uid"]),
        waitlist=service().waitlist_for(session["uid"]),
        tier_ladder=service().tier_ladder(),
    )


@bp.route("/items")
@login_required("student")
def items():
    category = request.args.get("category", "")
    everything = service().list_equipment()

    return render_template(
        "client/items.html",
        items=[e for e in everything if not category or e.category == category],
        categories=sorted({e.category for e in everything}),
        category=category,
        waitlist=service().waitlist_for(session["uid"]),
        today=date.today().isoformat(),
        times=service().time_slots(),
    )


@bp.post("/reserve/<int:equipment_id>")
@login_required("student")
def reserve(equipment_id):
    form = request.form

    return run_action(
        lambda: service().reserve(
            session["uid"],
            equipment_id,
            form.get("quantity"),
            form.get("borrow_date"),
            form.get("slot"),
            form.get("return_date", ""),
        ),
        "Reservation sent. Wait for staff approval.",
        "student.items",
    )


@bp.post("/waitlist/<int:equipment_id>")
@login_required("student")
def waitlist(equipment_id):
    return run_action(
        lambda: service().join_waitlist(
            session["uid"], equipment_id
        ),
        "You joined the waitlist. We'll notify you here when the item becomes available.",
        "student.items",
    )


@bp.route("/borrowed")
@login_required("student")
def borrowed():
    return render_template(
        "client/borrowed.html",
        rows=service().views(user_id=session["uid"]),
        waitlist=service().waitlist_for(session["uid"]),
    )


@bp.post("/cancel/<int:reservation_id>")
@login_required("student")
def cancel(reservation_id):
    return run_action(
        lambda: service().change_status(
            reservation_id, "cancelled", session["uid"]
        ),
        "Reservation cancelled.",
        "student.borrowed",
    )


@bp.post("/extend/<int:reservation_id>")
@login_required("student")
def extend(reservation_id):
    return run_action(
        lambda: service().extend(reservation_id, session["uid"]),
        "Return date extended by one day.",
        "student.borrowed",
    )


@bp.route("/profile")
@login_required("student")
def profile():
    return render_template(
        "client/profile.html",
        user=service().get_user(session["uid"]),
        s=service().student_stats(session["uid"]),
        tier=service().student_tier(session["uid"]),
        tier_ladder=service().tier_ladder(),
        questions=SECURITY_QUESTIONS,
    )


@bp.post("/profile/security")
@login_required("student")
def security():
    return run_action(
        lambda: service().set_security(
            session["uid"],
            request.form.get("current_password", ""),
            request.form.get("security_question", ""),
            request.form.get("security_answer", ""),
        ),
        "Your account recovery question has been updated.",
        "student.profile",
    )


@bp.post("/profile/photo")
@login_required("student")
def profile_photo():
    try:
        save_profile_photo(
            request.files.get("photo"),
            session["uid"],
        )
    except ValueError as error:
        flash(str(error), "error")
        return redirect(url_for("student.profile"))
    except Exception:
        flash(
            "The profile photo could not be saved. Please try again.",
            "error",
        )
        return redirect(url_for("student.profile"))

    flash("Your profile photo has been updated.", "ok")
    return redirect(url_for("student.profile"))