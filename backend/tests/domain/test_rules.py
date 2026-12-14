import pytest

from tirasvakti.domain.errors import (
    CancelWindowClosed,
    DailyLimitReached,
    DomainError,
    InvalidInput,
    NotFound,
    SlotUnavailable,
)
from tirasvakti.domain.rules import normalize_name, normalize_phone


@pytest.mark.parametrize(
    "raw",
    ["0555 111 22 33", "+90 (555) 111-22-33", "905551112233", "5551112233"],
)
def test_phone_formats_normalize(raw: str) -> None:
    assert normalize_phone(raw) == "+905551112233"


@pytest.mark.parametrize(
    "raw",
    ["0312 111 22 33", "+49 151 1234567", "555 111 22", "", "0555 111 22 3a"],
)
def test_phone_rejects_non_mobile_or_foreign(raw: str) -> None:
    with pytest.raises(InvalidInput):
        normalize_phone(raw)


def test_name_is_trimmed_and_collapsed() -> None:
    assert normalize_name("  Ali   Kaya ") == "Ali Kaya"


def test_name_length_limits() -> None:
    assert normalize_name("Al") == "Al"
    assert normalize_name("a" * 60) == "a" * 60
    for bad in ("A", "a" * 61, "   "):
        with pytest.raises(InvalidInput):
            normalize_name(bad)


def test_error_codes() -> None:
    assert NotFound.code == "not_found"
    assert InvalidInput.code == "invalid_input"
    assert SlotUnavailable.code == "slot_unavailable"
    assert DailyLimitReached.code == "daily_limit"
    assert CancelWindowClosed.code == "cancel_window_closed"
    assert str(NotFound("booking not found")) == "booking not found"
    assert issubclass(NotFound, DomainError)


@pytest.mark.parametrize("raw", ["Ali\x00Kaya", "Ali\u202eKaya", "Ali\u200bKaya", "Ali\x07"])
def test_name_rejects_control_and_format_characters(raw: str) -> None:
    with pytest.raises(InvalidInput):
        normalize_name(raw)


def test_phone_rejects_non_ascii_digits() -> None:
    with pytest.raises(InvalidInput):
        normalize_phone("5\u0663\u0662 111 22 33")
