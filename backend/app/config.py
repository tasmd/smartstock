"""Server-owned configuration; no embedded development credentials."""

import os
from dataclasses import dataclass, field
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Settings:
    # This protects the legacy administrative hook, not browser authentication.
    admin_token: str | None = field(default=None, repr=False)
    database_url: str | None = field(default=None, repr=False)
    allowed_origin: str = "http://localhost:5173"
    secure_cookie: bool = True
    session_hours: int = 12

    def __post_init__(self) -> None:
        origin = urlsplit(self.allowed_origin)
        if (
            origin.scheme not in ("http", "https")
            or not origin.netloc
            or (
                origin.path or origin.query or origin.fragment or origin.username or origin.password
            )
        ):
            raise ValueError("SMARTSTOCK_ALLOWED_ORIGIN must be an HTTP(S) origin")
        if not 1 <= self.session_hours <= 168:
            raise ValueError("Session lifetime must be 1-168 hours")
        if self.database_url and not self.database_url.startswith(("postgresql://", "postgres://")):
            raise ValueError("SMARTSTOCK_DATABASE_URL must use PostgreSQL")
        if self.admin_token is not None and (
            len(self.admin_token) < 32
            or len(self.admin_token) > 256
            or not self.admin_token.isascii()
            or any(c.isspace() for c in self.admin_token)
        ):
            raise ValueError(
                "SMARTSTOCK_ADMIN_TOKEN must be 32-256 ASCII characters without whitespace"
            )

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            admin_token=os.getenv("SMARTSTOCK_ADMIN_TOKEN") or None,
            database_url=os.getenv("SMARTSTOCK_DATABASE_URL") or None,
            allowed_origin=os.getenv("SMARTSTOCK_ALLOWED_ORIGIN", "http://localhost:5173"),
            secure_cookie=os.getenv("SMARTSTOCK_SECURE_COOKIE", "1") != "0",
            session_hours=int(os.getenv("SMARTSTOCK_SESSION_HOURS", "12")),
        )
