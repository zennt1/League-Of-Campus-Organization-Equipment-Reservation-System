import os
from flask import Blueprint, Response, abort, current_app, flash, jsonify, redirect, render_template, request, session, url_for
from exceptions import LCOError
import config
from .helpers import login_required, run_action, service
from .photo_uploads import save_profile_photo
from .equipment_uploads import save_equipment_photo, validate_equipment_photo, remove_equipment_photo, delete_equipment_photo_file

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/dashboard")
@login_required("admin")
def dashboard():
    return render_template("admin/dashboard.html", s=service().admin_stats(), d=service().admin_dashboard_data())


@bp.route("/superadmin/dashboard")
@login_required("superadmin")
def superadmin_dashboard():
    return render_template("admin/superadmin_dashboard.html", d=service().superadmin_dashboard_data())


@bp.route("/superadmin/api/live")
@login_required("superadmin")
def superadmin_live():
    from flask import jsonify
    return jsonify(service().live())


# ---- reservation pages (all share templates/admin/reservations.html)
def _page(title, subtitle, rows, show_tabs=False, current=None, waitlists=None, student_id=""):
    return render_template("admin/reservations.html", title=title, subtitle=subtitle,
                           rows=rows, show_tabs=show_tabs, current=current,
                           waitlists=waitlists, student_id=student_id)


@bp.route("/reservations")
@login_required("admin")
def reservations():
    status = request.args.get("status") or None
    student_id = request.args.get("student_id", "").strip()
    needle = student_id.casefold()
    waitlists = service().admin_waitlists()
    if needle:
        waitlists = [row for row in waitlists
                     if needle in str(row.get("student_id", "")).casefold()]
    if status == "waitlist":
        return _page("Reservations", "Manage reservations and waitlist requests.", [],
                     show_tabs=True, current=status, waitlists=waitlists, student_id=student_id)
    rows = service().views(status=status)
    if needle:
        rows = [row for row in rows
                if needle in str(row.get("student_id", "")).casefold()]
    return _page("Reservations", "Every reservation, with filters by status.",
                 rows, show_tabs=True, current=status, waitlists=waitlists, student_id=student_id)
    # Waitlists are displayed within the Reservations page.



def _back(anchor=None):
    """Return to the admin page that initiated the action, preserving its query."""
    page = request.form.get("next", "")
    if not page.startswith("/admin/"):
        return "admin.reservations"
    # Keep the original query (tab_id, status, and Student ID search) intact.
    page = page.split("#", 1)[0]
    return f"{page}#{anchor}" if anchor else page


@bp.post("/reservations/<int:reservation_id>/status")
@login_required("admin")
def change_status(reservation_id):
    status, note = request.form.get("status", ""), request.form.get("note", "")
    return run_action(lambda: service().change_status(reservation_id, status, note=note),
                      f"Marked as {status}.", _back())


@bp.post("/reservations/<int:reservation_id>/overdue")
@login_required("admin")
def mark_overdue(reservation_id):
    comment = request.form.get("note", "")
    return run_action(lambda: service().mark_overdue(reservation_id, comment),
                      "Marked overdue. The student has been warned.", _back())



@bp.route("/reservations/waitlist")
@login_required("admin")
def waitlists():
    student_id = request.args.get("student_id", "").strip()
    needle = student_id.casefold()
    waitlists = service().admin_waitlists()
    if needle:
        waitlists = [row for row in waitlists
                     if needle in str(row.get("student_id", "")).casefold()]
    return render_template("admin/reservations.html", title="Waitlist management",
                          subtitle="Review waitlist requests, adjust queue priority, and approve or reject requests.",
                          rows=[], show_tabs=False, current=None, waitlists=waitlists,
                          student_id=student_id)

@bp.post("/waitlist/<int:waitlist_id>/update")
@login_required("admin")
def update_waitlist(waitlist_id):
    f=request.form
    # Preserve the submitted page URL (including tab_id and search query), then
    # return the browser to the waitlist section after saving.
    return run_action(lambda: service().update_waitlist(waitlist_id, f.get("status") or None,
                      f.get("comment")), "Waitlist updated.", _back(anchor="waitlists"))

# ---- equipment (CRUD)
@bp.route("/equipment")
@login_required("admin")
def equipment():
    return render_template("admin/equipment.html", items=service().list_equipment(), conditions=config.CONDITIONS)


@bp.post("/equipment/add")
@login_required("admin")
def add_equipment():
    f = request.form
    equipment_id = None
    try:
        equipment_id = service().add_equipment(
            f["name"], f["category"], f["total"], f["condition"], f.get("price", 0)
        )
        upload = request.files.get("image")
        if upload and upload.filename:
            save_equipment_photo(upload, equipment_id)
        flash("Item added.", "ok")
    except (LCOError, ValueError) as error:
        if equipment_id is not None:
            try:
                service().delete_equipment(equipment_id)
            except Exception:
                pass
        flash(str(error), "error")
    except Exception:
        if equipment_id is not None:
            try:
                service().delete_equipment(equipment_id)
            except Exception:
                pass
        flash("The equipment image could not be saved. Please try again.", "error")
    return redirect(url_for("admin.equipment"))


@bp.post("/equipment/<int:equipment_id>/update")
@login_required("admin")
def update_equipment(equipment_id):
    f = request.form
    try:
        item = next((item for item in service().list_equipment() if item.id == equipment_id), None)
        if item is None:
            abort(404)
        upload = request.files.get("image")
        if upload and upload.filename:
            validate_equipment_photo(upload)
        service().update_equipment(
            equipment_id, f["name"], f["category"], f["total"],
            f["condition"], f.get("price", 0), item.icon
        )
        if upload and upload.filename:
            save_equipment_photo(upload, equipment_id)
        flash("Item updated.", "ok")
    except (LCOError, ValueError) as error:
        flash(str(error), "error")
    except Exception:
        flash("The equipment image could not be saved. Please try again.", "error")
    return redirect(url_for("admin.equipment"))


@bp.post("/equipment/<int:equipment_id>/image/remove")
@login_required("admin")
def remove_equipment_image(equipment_id):
    try:
        remove_equipment_photo(equipment_id)
        flash("Equipment photograph removed.", "ok")
    except LCOError as error:
        flash(str(error), "error")
    except Exception:
        flash("The equipment photograph could not be removed. Please try again.", "error")
    return redirect(url_for("admin.equipment"))


@bp.post("/equipment/<int:equipment_id>/delete")
@login_required("admin")
def delete_equipment(equipment_id):
    try:
        item = next((item for item in service().list_equipment() if item.id == equipment_id), None)
        if item is None:
            abort(404)
        service().delete_equipment(equipment_id)
        if item.image:
            delete_equipment_photo_file(item.image)
        flash("Item deleted.", "ok")
    except LCOError as error:
        flash(str(error), "error")
    return redirect(url_for("admin.equipment"))


# ---- users
@bp.route("/users")
@login_required("admin")
def users():
    return render_template("admin/users.html", students=service().list_students())


@bp.post("/users/<int:user_id>/warning")
@login_required("admin")
def warn_user(user_id):
    turn_on, comment = request.form.get("value") == "on", request.form.get("comment", "")
    return run_action(lambda: service().set_warning(user_id, turn_on, comment),
                      "Warning added." if turn_on else "Warning removed.", "admin.users")


@bp.post("/users/<int:user_id>/<field>")
@login_required("admin")
def update_user(user_id, field):
    turn_on = request.form.get("value") == "on"
    return run_action(lambda: service().set_user_status(user_id, field, turn_on),
                      f"User {field} setting updated.", "admin.users")


# ---- reports
@bp.route("/reports")
@login_required("admin")
def reports():
    start, end = request.args.get("date_from") or None, request.args.get("date_to") or None
    section = request.args.get("section") or None
    return render_template("admin/reports.html", r=service().report(start, end, section),
                           sections=service().sections(), start=start, end=end, section=section)


# ---- borrowing times
@bp.route("/availability", methods=["GET", "POST"])
@login_required("admin")
def availability():
    if request.method == "POST":
        service().set_open_hours(request.form.getlist("open"))
        flash("Borrowing times saved.", "ok")
        return redirect(url_for("admin.availability"))
    return render_template("admin/availability.html", times=service().time_slots())


# ---- penalties and downloads
@bp.post("/users/<int:user_id>/settle")
@login_required("admin")
def settle(user_id):
    return run_action(lambda: service().settle_student(user_id), "Account settled and access restored.", "admin.users")


@bp.post("/equipment/<int:equipment_id>/repair")
@login_required("admin")
def repair_equipment(equipment_id):
    return run_action(lambda: service().repair_equipment(equipment_id), "Damaged units set back to Good.", "admin.equipment")


@bp.route("/export/<dataset>/<fmt>")
@login_required("admin")
def export(dataset, fmt):
    if fmt not in ("csv", "txt"):
        abort(404)
    try:
        text, name, mimetype = current_app.config["EXPORTS"].render(dataset, fmt)
    except LCOError:
        abort(404)
    return Response(text, mimetype=mimetype, headers={"Content-Disposition": f"attachment; filename=lco-{name}"})


# ---- overdue: cancel a hand-made mark
@bp.post("/reservations/<int:reservation_id>/overdue/cancel")
@login_required("admin")
def cancel_overdue(reservation_id):
    return run_action(lambda: service().cancel_overdue(reservation_id), "Overdue mark cancelled.", _back())


# ---- equipment: save every row at once
@bp.post("/equipment/save-all")
@login_required("admin")
def save_all_equipment():
    f = request.form

    def save():
        for item in service().list_equipment():
            i = item.id
            service().update_equipment(i, f.get(f"name_{i}", item.name), f.get(f"category_{i}", item.category),
                                       f.get(f"total_{i}", item.total), f.get(f"condition_{i}", item.condition),
                                       f.get(f"price_{i}", item.price), item.icon)
    return run_action(save, "All changes saved.", "admin.equipment")


# ---- live tracker data
@bp.route("/api/live")
@login_required("admin")
def live():
    return jsonify(service().live())


# ---- admin's own information
@bp.route("/profile", methods=["GET", "POST"])
@login_required("admin")
def profile():
    if request.method == "POST":
        f = request.form
        return run_action(lambda: service().update_admin_info(session["uid"], f["name"], f["position"], f["phone"]),
                          "Your information was updated.", "admin.profile")
    return render_template("admin/profile.html", user=service().get_user(session["uid"]))


@bp.post("/profile/photo")
@login_required("admin")
def profile_photo():
    try:
        save_profile_photo(
            request.files.get("photo"),
            session["uid"],
        )
    except ValueError as error:
        flash(str(error), "error")
        return redirect(url_for("admin.profile"))
    except Exception:
        flash(
            "The profile photo could not be saved. Please try again.",
            "error",
        )
        return redirect(url_for("admin.profile"))

    flash("Profile photo updated.", "ok")
    return redirect(url_for("admin.profile"))


# ---- superadmin: creates admin accounts and nothing else
@bp.route("/admins")
@login_required("superadmin")
def admins():
    return render_template("admin/admins.html", admins=service().list_admins())


@bp.post("/admins/add")
@login_required("superadmin")
def add_admin():
    f = request.form
    return run_action(lambda: service().register_admin(f["name"], f["email"], f["position"], f["phone"], f["password"]),
                      "Admin account created.", "admin.admins")
