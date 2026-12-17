import argparse
import getpass
import sys
from collections.abc import Callable
from datetime import UTC, datetime

from tirasvakti.domain.errors import InvalidInput
from tirasvakti.domain.ports import UnitOfWork
from tirasvakti.services.auth import AuthService
from tirasvakti.services.privacy import purge_personal_data
from tirasvakti.settings import demo_enabled


def now() -> datetime:
    return datetime.now(UTC)


def build_uow_factory() -> Callable[[], UnitOfWork]:  # pragma: no cover (wiring only)
    from tirasvakti.adapters.db.uow import SqlUnitOfWork
    from tirasvakti.container import make_engine
    from tirasvakti.settings import database_url

    engine = make_engine(database_url())
    return lambda: SqlUnitOfWork(engine)


def build_auth() -> AuthService:  # pragma: no cover (wiring only; tests replace it)
    return AuthService(build_uow_factory(), now)


def build_demo_reset() -> Callable[[], None]:  # pragma: no cover (wiring only; tests replace it)
    from tirasvakti.adapters.db.uow import SqlUnitOfWork
    from tirasvakti.container import make_engine
    from tirasvakti.demo import seed_demo, wipe_all
    from tirasvakti.settings import database_url

    engine = make_engine(database_url())

    def reset() -> None:
        wipe_all(engine)
        seed_demo(lambda: SqlUnitOfWork(engine), now)

    return reset


def reset_demo() -> int:
    # It empties every table: never let it run against a real shop by mistake.
    if not demo_enabled():
        print("reset-demo runs only with DEMO=true", file=sys.stderr)
        return 1
    build_demo_reset()()
    print("demo data reset")
    return 0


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
    commands.add_parser(
        "purge-personal-data", help="erase customer names and phones 30 days after the visit"
    )
    commands.add_parser(
        "reset-demo", help="wipe everything and fill the demo shop (only with DEMO=true)"
    )
    args = parser.parse_args(argv)
    if args.command == "create-owner":
        return create_owner(args.email)
    if args.command == "reset-demo":
        return reset_demo()
    count = purge_personal_data(build_uow_factory(), now())
    print(f"erased {count} bookings")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
