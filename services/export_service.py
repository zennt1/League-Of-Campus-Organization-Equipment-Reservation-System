"""Builds downloadable records (CSV or TXT) for the admin."""
import csv
import io
from datetime import datetime
from exceptions import NotFoundError
from utils import pretty_time


class ExportService:
    TITLES = {"history": "Borrowing and return history", "stock": "Item stock",
              "students": "All student accounts", "penalties": "Damaged and lost item penalties"}

    def __init__(self, service, penalties):
        self._svc, self._pen = service, penalties

    def _table(self, dataset):
        svc = self._svc
        if dataset == "history":
            return (["ID", "Student ID", "Borrower", "Class", "Email", "Item", "Qty", "Pick-up date", "Pick-up time",
                     "Return by", "Status", "Checked out at", "Returned at", "Late fee (PHP)", "Staff comment"],
                    [[r["id"], r["student_id"], r["student"], r["section"], r["email"], r["item"], r["quantity"],
                      r["borrow_date"], pretty_time(r["slot"]), r["return_by"], "overdue" if r["overdue"] else r["status"],
                      r["checked_out_at"], r["returned_at"], r["fine"], r["note"]] for r in svc.views()])
        if dataset == "stock":
            return (["Item", "Category", "Condition", "Total", "On shelf", "Damaged", "Price (PHP)"],
                    [[e.name, e.category, e.condition, e.total, e.available, e.damaged, e.price] for e in svc.list_equipment()])
        if dataset == "students":
            rows = []
            for s in svc.list_students():
                u, appt = s["user"], s["appointment"]
                status = "Blocked" if u.blocked else "On hold" if s["penalty"] else "Warning" if u.warned else "Good standing"
                rows.append([u.student_id, u.name, u.email, u.section, u.created_on, status, u.warning_comment, s["overdue"],
                             s["penalty"]["amount"] if s["penalty"] else "",
                             f"{appt['date']} {pretty_time(appt['time'])}" if appt else ""])
            return (["Student ID", "Name", "Email / username", "Class", "Registered on", "Status", "Warning comment",
                     "Overdue items", "Amount to settle (PHP)", "Office appointment"], rows)
        if dataset == "penalties":
            def who(uid):
                user = svc.get_user(uid)
                return user.student_id, user.name
            return (["Student ID", "Borrower", "Item", "Reason", "Amount (PHP)", "Status", "Reported on", "Settled on"],
                    [[*who(p["user_id"]), p["item"], p["kind"], p["amount"], p["status"], p["created_on"], p["resolved_on"]]
                     for p in self._pen.list_all()])
        raise NotFoundError("Unknown record type.")

    def render(self, dataset, fmt):
        headers, rows = self._table(dataset)
        rows = [[str(v) for v in row] for row in rows]
        if fmt == "csv":
            out = io.StringIO()
            csv.writer(out).writerows([headers] + rows)
            return "\ufeff" + out.getvalue(), f"{dataset}.csv", "text/csv"
        widths = [max(len(c) for c in col) for col in zip(*([headers] + rows))]
        line = lambda row: " | ".join(v.ljust(w) for v, w in zip(row, widths))
        text = [f"LCO Equipment: {self.TITLES[dataset]}", f"Generated {datetime.now():%Y-%m-%d %H:%M}", "",
                line(headers), "-+-".join("-" * w for w in widths)] + [line(r) for r in rows]
        return "\n".join(text) + "\n", f"{dataset}.txt", "text/plain"
