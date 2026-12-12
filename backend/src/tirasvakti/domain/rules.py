import re

from tirasvakti.domain.errors import InvalidInput

NAME_MIN = 2
NAME_MAX = 60


def normalize_phone(raw: str) -> str:
    """Turkish mobile numbers only, stored as +905XXXXXXXXX."""
    if re.search(r"[^\d\s()+-]", raw):
        raise InvalidInput("phone has invalid characters")
    digits = re.sub(r"\D", "", raw)
    for prefix in ("90", "0"):
        if len(digits) > 10 and digits.startswith(prefix):
            digits = digits[len(prefix) :]
            break
    if len(digits) != 10 or not digits.startswith("5"):
        raise InvalidInput("phone must be a Turkish mobile number")
    return "+90" + digits


def normalize_name(raw: str) -> str:
    name = " ".join(raw.split())
    if not NAME_MIN <= len(name) <= NAME_MAX:
        raise InvalidInput(f"name must be {NAME_MIN} to {NAME_MAX} characters")
    return name
