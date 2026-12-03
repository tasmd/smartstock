"""Server-owned configuration; no embedded development credentials."""

import os
from dataclasses import dataclass, field
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Settings:
    # This protects the administrative hook when Noyau gateway mode is not used.
    admin_token: str | None = field(default=None, repr=False)
    database_url: str | None = field(default=None, repr=False)
    allowed_origin: str = "http://127.0.0.1:5173"
    secure_cookie: bool = True
    session_hours: int = 12
    noyau_url: str | None = None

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
        if self.noyau_url is not None:
            parsed_noyau = urlsplit(self.noyau_url)
            if (
                parsed_noyau.scheme not in ("http", "https")
                or not parsed_noyau.netloc
                or parsed_noyau.query
                or parsed_noyau.fragment
                or parsed_noyau.username
                or parsed_noyau.password
            ):
                raise ValueError("SMARTSTOCK_NOYAU_URL must be an HTTP(S) URL")
            object.__setattr__(self, "noyau_url", self.noyau_url.rstrip("/"))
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
        admin_token = os.getenv("SMARTSTOCK_ADMIN_TOKEN") or None
        noyau_url = os.getenv("SMARTSTOCK_NOYAU_URL") or os.getenv("NOYAU_URL") or None
        if admin_token is None and noyau_url is None:
            # Match teacher's agent-exemple/main.py zero-config default.
            noyau_url = "http://localhost:8000"
        return cls(
            admin_token=admin_token,
            database_url=os.getenv("SMARTSTOCK_DATABASE_URL") or None,
            allowed_origin=os.getenv("SMARTSTOCK_ALLOWED_ORIGIN", "http://127.0.0.1:5173"),
            secure_cookie=os.getenv("SMARTSTOCK_SECURE_COOKIE", "1") != "0",
            session_hours=int(os.getenv("SMARTSTOCK_SESSION_HOURS", "12")),
            noyau_url=noyau_url,
        )
