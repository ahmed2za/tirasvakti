import os
from dataclasses import dataclass


@dataclass(frozen=True)
class ShopInfo:
    name: str
    address: str
    phone: str
    # The public demo: the booking page warns visitors and the login page shows the demo account.
    demo: bool = False


@dataclass(frozen=True)
class Settings:
    database_url: str
    shop: ShopInfo
    trusted_proxies: frozenset[str]
    cookie_secure: bool


def _required(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"{name} is not set")
    return value


def database_url() -> str:
    return _required("DATABASE_URL")


def demo_enabled() -> bool:
    return os.environ.get("DEMO", "").lower() == "true"


def load_settings() -> Settings:
    proxies = os.environ.get("TRUSTED_PROXIES", "")
    return Settings(
        database_url=database_url(),
        shop=ShopInfo(
            name=_required("SHOP_NAME"),
            address=_required("SHOP_ADDRESS"),
            phone=_required("SHOP_PHONE"),
            demo=demo_enabled(),
        ),
        trusted_proxies=frozenset(p.strip() for p in proxies.split(",") if p.strip()),
        # Only for local http runs; production always sends Secure cookies.
        cookie_secure=os.environ.get("COOKIE_SECURE", "true").lower() != "false",
    )
