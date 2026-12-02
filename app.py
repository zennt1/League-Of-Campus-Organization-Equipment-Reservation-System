"""Entry point: builds the app and wires storage -> service -> routes."""
import os
from datetime import timedelta
from urllib.parse import urlencode
from uuid import uuid4
from flask import Flask, abort, current_app, redirect, request, session

import config
from storage import JsonStorage
from services import ReservationService
from services.penalty_service import PenaltyService
from services.appointment_service import AppointmentService
from services.export_service import ExportService
from services.security_service import LoginGuard
from utils import pretty_time, sentence
from sessions import TabSessionInterface, current_tab_id
from routes import main, auth, student, admin


def create_app():
    app = Flask(__name__)
    app.secret_key = config.SECRET_KEY
    # A distinct signed Flask cookie is selected for each browser tab.
    app.session_interface = TabSessionInterface()
    app.permanent_session_lifetime = timedelta(hours=8)
    app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024   # profile and equipment photos: 5 MB max
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_HTTPONLY"] = True

    @app.url_defaults
    def add_tab_id(endpoint, values):
        """Keep internal navigation and form actions inside the current tab session."""
        tab_id = current_tab_id()
        if tab_id and "tab_id" not in values:
            values["tab_id"] = tab_id

    @app.before_request
    def establish_tab_session():
        """Give each newly opened tab its own session-cookie namespace."""
        if current_app.testing or current_tab_id():
            return None
        if request.method != "GET":
            abort(400, description="This request is missing its browser-tab session identifier.")
        query = request.args.to_dict(flat=False)
        query["tab_id"] = [uuid4().hex]
        return redirect(f"{request.path}?{urlencode(query, doseq=True)}")

    path = lambda name: os.path.join(config.DATA_DIR, f"{name}.json")
    penalties = PenaltyService(JsonStorage(path("penalties")))
    service = ReservationService(
        users=JsonStorage(path("users")),
        equipment=JsonStorage(path("equipment")),
        reservations=JsonStorage(path("reservations")),
        settings=JsonStorage(path("settings")),
        penalties=penalties,
        appointments=AppointmentService(JsonStorage(path("appointments"))),
        waitlists=JsonStorage(path("waitlists")),
    )
    app.config.update(SERVICE=service, PENALTIES=penalties, EXPORTS=ExportService(service, penalties),
                       GUARD=LoginGuard(JsonStorage(path("login_attempts"))))
    app.add_template_filter(pretty_time, "pretty_time")
    app.add_template_filter(sentence, "sentence")

    @app.context_processor
    def current_student():
        """Lets every student page show the staff warning banner."""
        try:
            svc = app.config["SERVICE"]
            if session.get("role") == "student":
                late = [r for r in svc.views(user_id=session["uid"]) if r["overdue"]]
                return {"me": svc.get_user(session["uid"]), "student_tier": svc.student_tier(session["uid"]),
                        "fines": late, "fine_total": sum(r["fine"] for r in late)}
            if session.get("role") == "admin":
                return {"profile_user": svc.get_user(session["uid"])}
        except Exception:
            return {}
        return {}

    for blueprint in (main.bp, auth.bp, student.bp, admin.bp):
        app.register_blueprint(blueprint)
    return app


if __name__ == "__main__":
    create_app().run(debug=True)
