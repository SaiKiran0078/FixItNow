"""Settings come from environment variables (and an optional backend/.env file)."""
from __future__ import annotations

import os
from dataclasses import dataclass, replace
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

ROOT = Path(__file__).resolve().parent.parent
DEV_SECRET = "dev-only-secret-change-me"


def _read_env_file(path: Path) -> None:
    if not path.is_file():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class Settings:
    env: str = "development"
    database_url: str = "sqlite:///fixitnow.db"
    jwt_secret: str = DEV_SECRET
    token_ttl_hours: int = 24 * 7
    cors_origins: tuple[str, ...] = ("http://localhost:5173",)
    timezone: str = "Asia/Kolkata"  # decides what "today" and "now" mean for booking slots
    trust_proxy: bool = False
    rate_limit_max: int = 30
    seed_demo: bool = False
    cancel_cutoff_hours: int = 2  # a customer can cancel a confirmed job until this many hours before it starts
    admin_review_token: str = ""  # optional secret for reviewer-only provider verification approvals
    admin_dashboard_token: str = ""  # separate token for operational admin dashboard
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""
    platform_commission_bps: int = 1000  # 10% platform fee; set explicitly in production business rules
    client_dist: Path = ROOT.parent / "frontend" / "dist"

    @property
    def production(self) -> bool:
        return self.env == "production"


def load_settings(**overrides) -> Settings:
    _read_env_file(ROOT / ".env")
    e = os.environ
    settings = Settings(
        env=e.get("APP_ENV", e.get("NODE_ENV", "development")),
        database_url=e.get("DATABASE_URL", "sqlite:///fixitnow.db"),
        jwt_secret=e.get("JWT_SECRET", DEV_SECRET),
        token_ttl_hours=int(e.get("TOKEN_TTL_HOURS", str(24 * 7))),
        cors_origins=tuple(o.strip() for o in e.get("CORS_ORIGIN", "http://localhost:5173").split(",") if o.strip()),
        timezone=e.get("APP_TIMEZONE", "Asia/Kolkata"),
        trust_proxy=e.get("TRUST_PROXY", "").lower() in ("1", "true", "yes"),
        rate_limit_max=int(e.get("RATE_LIMIT_MAX", "30")),
        seed_demo=e.get("SEED_DEMO", "").lower() == "true",
        cancel_cutoff_hours=int(e.get("CANCEL_CUTOFF_HOURS", "2")),
        admin_review_token=e.get("ADMIN_REVIEW_TOKEN", ""),
        admin_dashboard_token=e.get("ADMIN_DASHBOARD_TOKEN", ""),
        razorpay_key_id=e.get("RAZORPAY_KEY_ID", ""),
        razorpay_key_secret=e.get("RAZORPAY_KEY_SECRET", ""),
        razorpay_webhook_secret=e.get("RAZORPAY_WEBHOOK_SECRET", ""),
        platform_commission_bps=int(e.get("PLATFORM_COMMISSION_BPS", "1000")),
        client_dist=Path(e.get("CLIENT_DIST", str(ROOT.parent / "frontend" / "dist"))),
    )
    settings = replace(settings, **overrides)
    try:
        ZoneInfo(settings.timezone)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        raise RuntimeError(f'APP_TIMEZONE "{settings.timezone}" is not a valid IANA time zone (example: Asia/Kolkata)') from None
    if settings.admin_review_token and len(settings.admin_review_token) < 32:
        raise RuntimeError("ADMIN_REVIEW_TOKEN must be at least 32 characters when configured")
    if settings.admin_dashboard_token and len(settings.admin_dashboard_token) < 32:
        raise RuntimeError("ADMIN_DASHBOARD_TOKEN must be at least 32 characters when configured")
    if not 0 <= settings.platform_commission_bps <= 5000:
        raise RuntimeError("PLATFORM_COMMISSION_BPS must be between 0 and 5000 (0% to 50%)")
    if bool(settings.razorpay_key_id) != bool(settings.razorpay_key_secret):
        raise RuntimeError("RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET must both be configured")
    if settings.production and (settings.jwt_secret == DEV_SECRET or len(settings.jwt_secret) < 32 or settings.jwt_secret.lower().startswith(("change-me", "replace-with", "dev-secret"))):
        raise RuntimeError("JWT_SECRET must be a random string of at least 32 characters in production. Generate one with: openssl rand -hex 32")
    return settings
