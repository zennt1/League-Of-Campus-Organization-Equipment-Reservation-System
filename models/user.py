"""User model. Encapsulation: data is private (_x) and read through properties."""
from exceptions import ValidationError

ROLES = ("student", "admin", "superadmin")


class User:
    def __init__(self, id, name, email, password_hash, role="student", section="", warned=False, warning_comment="", blocked=False,
                 student_id="", created_on="", photo="", position="", phone="", reliability_streak=0,
                 security_question="", security_answer_hash=""):
        if role not in ROLES:
            raise ValidationError("Role must be student, admin, or superadmin.")
        if "@" not in email:
            raise ValidationError("Enter a valid email.")
        self._id = id
        self._name = name.strip()
        self._email = email.lower()
        self._password_hash = password_hash
        self._role = role
        self._section = section
        self._warned = warned
        self._warning_comment = warning_comment
        self._blocked = blocked
        self._student_id = student_id
        self._created_on = created_on
        self._photo = photo
        self._position = position
        self._phone = phone
        self._reliability_streak = max(0, int(reliability_streak or 0))
        self._security_question = security_question
        self._security_answer_hash = security_answer_hash

    @property
    def id(self):
        return self._id

    @property
    def name(self):
        return self._name

    @name.setter
    def name(self, value):
        self._name = str(value).strip()

    @property
    def position(self):
        return self._position

    @position.setter
    def position(self, value):
        self._position = str(value).strip()

    @property
    def phone(self):
        return self._phone

    @phone.setter
    def phone(self, value):
        self._phone = str(value).strip()

    @property
    def email(self):
        return self._email

    @property
    def role(self):
        return self._role

    @property
    def section(self):
        return self._section

    @property
    def warned(self):
        return self._warned

    @warned.setter
    def warned(self, value):
        self._warned = bool(value)

    @property
    def warning_comment(self):
        return self._warning_comment

    @warning_comment.setter
    def warning_comment(self, value):
        self._warning_comment = str(value).strip()

    @property
    def blocked(self):
        return self._blocked

    @blocked.setter
    def blocked(self, value):
        self._blocked = bool(value)

    @property
    def student_id(self):
        return self._student_id

    @property
    def created_on(self):
        return self._created_on

    @property
    def photo(self):
        return self._photo

    @photo.setter
    def photo(self, filename):
        self._photo = filename

    @property
    def reliability_streak(self):
        return self._reliability_streak

    @reliability_streak.setter
    def reliability_streak(self, value):
        self._reliability_streak = max(0, int(value or 0))

    def set_password_hash(self, password_hash):
        """Replace the stored password hash without exposing it through a public property."""
        self._password_hash = password_hash

    @property
    def security_question(self):
        return self._security_question

    @property
    def security_answer_hash(self):
        return self._security_answer_hash

    def set_security(self, question, answer_hash):
        self._security_question = question
        self._security_answer_hash = answer_hash

    @property
    def is_admin(self):
        return self._role == "admin"

    def to_dict(self):
        return {"id": self._id, "name": self._name, "email": self._email,
                "password_hash": self._password_hash, "role": self._role, "section": self._section,
                "warned": self._warned, "warning_comment": self._warning_comment,
                "blocked": self._blocked, "student_id": self._student_id,
                "created_on": self._created_on, "photo": self._photo,
                "position": self._position, "phone": self._phone,
                "reliability_streak": self._reliability_streak,
                "security_question": self._security_question,
                "security_answer_hash": self._security_answer_hash}

    @classmethod
    def from_dict(cls, data):
        return cls(data["id"], data["name"], data["email"], data["password_hash"], data["role"],
                   data.get("section", ""), data.get("warned", False), data.get("warning_comment", ""), data.get("blocked", False),
                   data.get("student_id", ""), data.get("created_on", ""), data.get("photo", ""),
                   data.get("position", ""), data.get("phone", ""), data.get("reliability_streak", 0),
                   data.get("security_question", ""), data.get("security_answer_hash", ""))
