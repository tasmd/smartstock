"""Server-owned configuration; no embedded development credentials."""

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    # This protects the legacy administrative hook, not browser authentication.
    admin_token: str | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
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
        return cls(admin_token=os.getenv("SMARTSTOCK_ADMIN_TOKEN") or None)
