from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from tirasvakti.domain.models import Booking


class DomainError(Exception):
    """A rule of the shop was broken; `code` is what the API and the web app see."""

    code = "domain_error"


class NotFound(DomainError):
    code = "not_found"


class InvalidInput(DomainError):
    code = "invalid_input"


class SlotUnavailable(DomainError):
    code = "slot_unavailable"


class DailyLimitReached(DomainError):
    code = "daily_limit"


class CancelWindowClosed(DomainError):
    code = "cancel_window_closed"


class Unauthorized(DomainError):
    code = "unauthorized"


class InvalidCredentials(DomainError):
    code = "invalid_credentials"


class UnsupportedMediaType(DomainError):
    code = "unsupported_media_type"


class ConflictingBookings(DomainError):
    """The change would strand active future bookings; the owner must move or cancel them first."""

    code = "conflicting_bookings"

    def __init__(self, message: str, bookings: list[Booking]) -> None:
        super().__init__(message)
        self.bookings = bookings
