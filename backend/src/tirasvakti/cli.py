import argparse
import getpass
import sys
from datetime import UTC, datetime

from tirasvakti.domain.errors import InvalidInput
from tirasvakti.services.auth import AuthService


def now() -> datetime:
    return datetime.now(UTC)


def build_auth() -> AuthService:  # pragma: no cover (wiring only; tests replace it)
    from tirasvakti.adapters.db.uow import SqlUnitOfWork
    from tirasvakti.container import make_engine
    from tirasvakti.settings import database_url

    engine = make_engine(database_url())
    return AuthService(lambda: SqlUnitOfWork(engine), now)


def create_owner(email: str) -> int:
    password = getpass.getpass("Password: ")
    if getpass.getpass("Again: ") != password:
        print("passwords do not match", file=sys.stderr)
        return 1
    try:
        build_auth().create_owner(email, password)
    except InvalidInput as error:
        print(error, file=sys.stderr)
        return 1
    print("owner created")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tirasvakti.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    owner = commands.add_parser("create-owner", help="create the shop owner's account")
    owner.add_argument("email")
    args = parser.parse_args(argv)
    return create_owner(args.email)


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
