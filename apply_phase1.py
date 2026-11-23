"""Run once from the project folder:  python apply_phase1.py
Makes the small edits Phase 1 needs in files that were NOT replaced wholesale.
Safe to run twice. It stops with a clear message if a file differs from what we expect."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))

NEW_METHODS = '''    # ---------- passwords and security question (Phase 1)
    @staticmethod
    def _check_password(password, confirm):
        if len(password) < 8:
            raise ValidationError("Your password needs at least 8 characters.")
        if not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
            raise ValidationError("Your password needs at least one letter and one number.")
        if password != confirm:
            raise ValidationError("The two passwords don't match.")

    @staticmethod
    def _check_security(question, answer):
        if question not in SECURITY_QUESTIONS:
            raise ValidationError("Choose a security question.")
        if len(norm_answer(answer)) < 2:
            raise ValidationError("Type an answer to your security question.")

    def reset_password(self, student_id, email, question, answer, new_password, confirm):
        """Students only. Needs student ID + school email + the security question and its answer."""
        self._check_password(new_password, confirm)
        student_id, email = student_id.strip().lower(), email.strip().lower()
        for data in self._users.all():
            if data["role"] == "student" and data.get("student_id", "").lower() == student_id and data["email"] == email:
                stored = data.get("security_answer_hash", "")
                if stored and data.get("security_question") == question and check_password_hash(stored, norm_answer(answer)):
                    data["password_hash"] = generate_password_hash(new_password)
                    self._users.update(data["id"], data)
                    return
                break
        raise BadCredentialsError("Those details don't match our records.")

    def set_security(self, user_id, current_password, question, answer):
        user = self.get_user(user_id)
        if not check_password_hash(user._password_hash, current_password):
            raise AuthError("Your current password is not correct.")
        self._check_security(question, answer)
        user.set_security(question, generate_password_hash(norm_answer(answer)))
        self._users.update(user_id, user.to_dict())

'''

PROFILE_CARD = '''<section class="card"><h2>Account recovery</h2>
  <form method="post" action="{{ url_for('student.security') }}" class="inline pad">
    <select name="security_question" required aria-label="Security question"><option value="">Choose a security question</option>
      {% for q in questions %}<option value="{{ q }}" {{ 'selected' if q == user.security_question }}>{{ q }}</option>{% endfor %}</select>
    <input name="security_answer" placeholder="Your answer" autocomplete="off" required aria-label="Answer">
    <input type="password" name="current_password" placeholder="Current password" autocomplete="current-password" required aria-label="Current password">
    <button class="btn sm">Save</button>
  </form>
  <small class="pad">Used when resetting password. {{ 'A security question is set.' if user.security_question else 'None set yet. Set one so you can recover your account.' }}</small></section>
'''

SEED_BLOCK = '''# demo security question for the sample students (answer: lco)
from services.security_service import norm_answer
_users = json.load(open("data/users.json"))
for _u in _users:
    if _u["role"] == "student":
        _u["security_question"] = "What was the name of your first pet?"
        _u["security_answer_hash"] = h(norm_answer("lco"))
json.dump(_users, open("data/users.json", "w"), indent=2)
print("Sample data created.")'''

EDITS = {
    "services/reservation_service.py": [
        ("from exceptions import AuthError, LimitError, OutOfStockError, ValidationError",
         "from exceptions import AuthError, BadCredentialsError, LimitError, OutOfStockError, ValidationError\nfrom .security_service import SECURITY_QUESTIONS, norm_answer",
         "from .security_service import"),
        ('raise AuthError("Wrong email or password.")',
         'raise BadCredentialsError("Wrong ID or password.")',
         'raise BadCredentialsError("Wrong ID or password.")'),
        ("def register_student(self, student_id, name, email, section, password, confirm):",
         'def register_student(self, student_id, name, email, section, password, confirm, question="", answer=""):',
         'confirm, question="", answer=""'),
        ('''        if len(password) < 6:
            raise ValidationError("Your password needs at least 6 characters.")
        if password != confirm:
            raise ValidationError("The two passwords don't match.")
''',
         "        self._check_password(password, confirm)\n        self._check_security(question, answer)\n",
         "self._check_security(question, answer)"),
        ("student_id=student_id, created_on=date.today().isoformat())",
         "student_id=student_id, created_on=date.today().isoformat(),\n                    security_question=question, security_answer_hash=generate_password_hash(norm_answer(answer)))",
         "security_answer_hash=generate_password_hash(norm_answer(answer))"),
        ("    def on_hold(self, user_id):", NEW_METHODS + "    def on_hold(self, user_id):", "def reset_password(self"),
    ],
    "templates/base.html": [
        ('<link rel="preconnect" href="https://fonts.googleapis.com">\n'
         '<link href="https://fonts.googleapis.com/css2?family=Lato:wght@400;700&display=swap" rel="stylesheet">',
         '{% include "_head.html" %}', '{% include "_head.html" %}'),
    ],
    "static/css/base.css": [
        ('font: 14px/1.5 Lato, "Segoe UI", system-ui, sans-serif;', 'font: 14px/1.5 Poppins, "Segoe UI", system-ui, sans-serif;', "14px/1.5 Poppins"),
    ],
    "templates/client/profile.html": [
        ('<div class="cols">', PROFILE_CARD + '<div class="cols">', "Account recovery"),
    ],
    "make_sample_data.py": [
        ('print("Sample data created.")', SEED_BLOCK, "security_answer_hash"),
    ],
}


def patch(rel, edits):
    path = os.path.join(ROOT, rel)
    if not os.path.exists(path):
        sys.exit(f"[{rel}] not found. Run this script from the project folder.")
    with open(path, encoding="utf-8", newline="") as f:
        text = f.read()
    nl = "\r\n" if "\r\n" in text else "\n"
    done = 0
    for old, new, marker in edits:
        if marker and marker in text:
            continue
        old, new = old.replace("\n", nl), new.replace("\n", nl)
        if text.count(old) != 1:
            sys.exit(f"[{rel}] could not find the expected text, so nothing was changed in this file:\n{old}\n"
                     "Edit it by hand (see PHASE1_README.md).")
        text = text.replace(old, new)
        done += 1
    if done:
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)
    print(f"{rel}: {'patched' if done else 'already up to date'}")


def seed_users():
    """Give the two sample students a demo security question (answer: lco) so reset works right away."""
    path = os.path.join(ROOT, "data", "users.json")
    if not os.path.exists(path):
        return
    from werkzeug.security import generate_password_hash
    sys.path.insert(0, ROOT)
    from services.security_service import norm_answer
    with open(path, encoding="utf-8") as f:
        users = json.load(f)
    changed = False
    for u in users:
        if u.get("role") == "student" and not u.get("security_question"):
            u["security_question"] = "What was the name of your first pet?"
            u["security_answer_hash"] = generate_password_hash(norm_answer("lco"))
            changed = True
    if changed:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(users, f, indent=2)
    print("data/users.json: " + ("demo security question added (answer: lco)" if changed else "already up to date"))


if __name__ == "__main__":
    for rel, edits in EDITS.items():
        patch(rel, edits)
    seed_users()
    print("Done. Now run: python app.py")
