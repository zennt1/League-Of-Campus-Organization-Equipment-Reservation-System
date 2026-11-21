import os
from datetime import date
from flask import Blueprint, current_app, flash, jsonify, redirect, render_template, request, session, url_for
from exceptions import LCOError
from .helpers import login_required, penalties, run_action, service

bp = Blueprint("student", __name__)


@bp.route("/dashboard")
@login_required("student")
def dashboard():
    mine = service().views(user_id=session["uid"])
    return render_template(
        "client/dashboard.html",
        s=service().student_stats(session["uid"]),
        recent=mine[:3],
        due=[r for r in mine if r["status"] == "borrowed"][:2],
        tier=service().student_tier(session["uid"]),
        waitlist=service().waitlist_for(session["uid"]),
        tier_ladder=service().tier_ladder(),
    )


@bp.route("/items")
@login_required("student")
def items():
    day = request.args.get("date", "")
    slot = request.args.get("slot", "")
    category = request.args.get("category", "")
    everything = service().list_equipment()
    return render_template(
        "client/items.html",
        items=[e for e in everything if not category or e.category == category],
        categories=sorted({e.category for e in everything}),
        times=service().time_slots(),
        day=day, slot=slot, category=category, return_date=request.args.get("return_date", ""),
        waitlist=service().waitlist_for(session["uid"]), today=date.today().isoformat(),
    )


@bp.post("/reserve/<int:equipment_id>")
@login_required("student")
def reserve(equipment_id):
    form = request.form
    return run_action(
        lambda: service().reserve(session["uid"], equipment_id, form.get("quantity"),
                                  form.get("borrow_date"), form.get("slot"), form.get("return_date", "")),
        "Reservation sent. Wait for staff approval.", "student.items")


@bp.post("/waitlist/<int:equipment_id>")
@login_required("student")
def waitlist(equipment_id):
    return run_action(lambda: service().join_waitlist(session["uid"], equipment_id),
                      "You joined the waitlist. We'll notify you here when the item becomes available.",
                      "student.items")


@bp.route("/borrowed")
@login_required("student")
def borrowed():
    return render_template("client/borrowed.html", rows=service().views(user_id=session["uid"]), waitlist=service().waitlist_for(session["uid"]))


@bp.post("/cancel/<int:reservation_id>")
@login_required("student")
def cancel(reservation_id):
    return run_action(lambda: service().change_status(reservation_id, "cancelled", session["uid"]),
                      "Reservation cancelled.", "student.borrowed")


@bp.post("/extend/<int:reservation_id>")
@login_required("student")
def extend(reservation_id):
    return run_action(lambda: service().extend(reservation_id, session["uid"]),
                      "Return date extended by one day.", "student.borrowed")


@bp.route("/profile")
@login_required("student")
def profile():
    return render_template("client/profile.html", user=service().get_user(session["uid"]),
                           s=service().student_stats(session["uid"]),
                           tier=service().student_tier(session["uid"]),
                           tier_ladder=service().tier_ladder())


# ---- account on hold (blocked, or a damaged/lost item to settle at the office)
@bp.route("/hold")
@login_required("student")
def hold():
    uid = session["uid"]
    if not service().on_hold(uid):
        return redirect(url_for("student.dashboard"))
    return render_template("client/hold.html", p=penalties().outstanding(uid), appointment=service().next_appointment(uid),
                           times=service().time_slots(), today=date.today().isoformat())


@bp.post("/appointment")
@login_required("student")
def appointment():
    try:
        service().book_appointment(session["uid"], request.form.get("date", ""), request.form.get("time", ""))
    except LCOError as error:
        flash(str(error), "error")
        return redirect(url_for("student.hold"))
    session.clear()                      # sign out, then show the reminder on the login page
    flash("Appointment set. Please go to the LCO office on that day to settle your account.", "ok")
    return redirect(url_for("auth.login"))


# ---- profile photo
@bp.post("/profile/photo")
@login_required("student")
def profile_photo():
    photo = request.files.get("photo")
    extension = photo.filename.rsplit(".", 1)[-1].lower() if photo and "." in photo.filename else ""
    header = photo.stream.read(12) if photo else b""
    if photo:
        photo.stream.seek(0)
    is_image = header.startswith((b"\x89PNG", b"\xff\xd8")) or (header[:4] == b"RIFF" and header[8:12] == b"WEBP")
    if extension not in ("png", "jpg", "jpeg", "webp") or not is_image:
        flash("Please choose a PNG, JPG or WEBP image.", "error")
    else:
        folder = os.path.join(current_app.static_folder, "uploads")
        os.makedirs(folder, exist_ok=True)
        name = f"user{session['uid']}.{extension}"
        photo.save(os.path.join(folder, name))
        service().set_photo(session["uid"], name)
        flash("Profile photo updated.", "ok")
    return redirect(url_for("student.profile"))


# ---- live tracker data (polled by the dashboard)
@bp.route("/api/live")
@login_required("student")
def live():
    return jsonify(service().live(session["uid"]))
