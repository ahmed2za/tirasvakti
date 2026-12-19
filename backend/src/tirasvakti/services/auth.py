import hashlib
import secrets
from collections.abc import Callable
from datetime import datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from tirasvakti.domain.errors import InvalidCredentials, InvalidInput, Unauthorized
from tirasvakti.domain.models import Owner
from tirasvakti.domain.ports import UnitOfWork

SESSION_DAYS = 7
PASSWORD_MIN = 12


def _hash(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def normalize_email(raw: str) -> str:
    email = raw.strip().lower()
    local, _, domain = email.partition("@")
    if not local or "." not in domain or len(email) > 254 or " " in email:
        raise InvalidInput("email is not valid")
    return email


class AuthService:
    def __init__(
        self,
        uow: Callable[[], UnitOfWork],
        clock: Callable[[], datetime],
        hasher: PasswordHasher | None = None,
        new_token: Callable[[], str] = lambda: secrets.token_urlsafe(32),
    ) -> None:
        self._uow = uow
        self._clock = clock
        self._hasher = hasher or PasswordHasher()
        self._new_token = new_token
        # Checked when the email is unknown, so both failures cost the same time.
        self._dummy_hash = self._hasher.hash(secrets.token_hex(16))

    def create_owner(self, email: str, password: str) -> int:
        email = normalize_email(email)
        if len(password) < PASSWORD_MIN:
            raise InvalidInput(f"password must be at least {PASSWORD_MIN} characters")
        with self._uow() as uow:
            if uow.owners.by_email(email) is not None:
                raise InvalidInput("an owner with this email exists")
            owner_id = uow.owners.add(email, self._hasher.hash(password))
            uow.commit()
        return owner_id

    def login(self, email: str, password: str) -> str:
        try:
            email = normalize_email(email)
        except InvalidInput:
            raise InvalidCredentials("wrong email or password") from None
        with self._uow() as uow:
            owner = uow.owners.by_email(email)
            if not self._verify(owner.password_hash if owner else self._dummy_hash, password):
                raise InvalidCredentials("wrong email or password")
            assert owner is not None  # noqa: S101 (the dummy hash never verifies)
            token = self._new_token()
            expires = self._clock() + timedelta(days=SESSION_DAYS)
            uow.sessions.delete_expired(self._clock())
            uow.sessions.add(owner.id, _hash(token), expires)
            uow.commit()
        return token

    def owner(self, token: str) -> Owner:
        now = self._clock()
        with self._uow() as uow:
            owner = uow.sessions.owner_for(_hash(token), now)
            if owner is None:
                raise Unauthorized("sign in first")
            # Sliding expiry: a phone used every day stays signed in; the repo writes at most daily.
            uow.sessions.extend(_hash(token), now + timedelta(days=SESSION_DAYS))
            uow.commit()
        return owner

    def logout(self, token: str) -> None:
        with self._uow() as uow:
            uow.sessions.delete(_hash(token))
            uow.commit()

    def _verify(self, password_hash: str, password: str) -> bool:
        try:
            return self._hasher.verify(password_hash, password)
        except VerificationError, InvalidHashError:
            return False
