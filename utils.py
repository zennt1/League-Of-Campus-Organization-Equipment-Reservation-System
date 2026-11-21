"""Small display helpers used by templates."""


def pretty_time(value):
    """'09:00' -> '9:00 AM'. Anything else is returned unchanged."""
    if isinstance(value, str) and value[2:3] == ":" and value[:2].isdigit():
        hour = int(value[:2])
        return f"{hour % 12 or 12}:{value[3:5]} {'AM' if hour < 12 else 'PM'}"
    return value or ""


def sentence(text):
    """Tidy staff comments: capital letter first, full stop last."""
    text = (text or "").strip()
    if not text:
        return ""
    text = text[0].upper() + text[1:]
    return text if text[-1] in ".!?" else text + "."
