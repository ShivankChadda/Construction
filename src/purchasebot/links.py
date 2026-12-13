"""Personal links to the records page.

Each head-office person gets their own link: /records?k=<token>. The token is an HMAC of their phone number,
so it only works while they are in the roster. Removing someone from the roster closes their link;
deleting data/records.key changes everyone's links.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import secrets
from pathlib import Path

from .roster import RECORDS_ROLES, Person, Roster

log = logging.getLogger(__name__)


class LinkKeys:
    def __init__(self, secret: bytes):
        self._secret = secret

    @classmethod
    def from_settings(cls, secret: str, database_path: str) -> "LinkKeys":
        if secret:
            return cls(secret.encode())
        base = Path(database_path).parent if database_path != ":memory:" else Path("data")
        path = base / "records.key"
        if path.exists():
            return cls(path.read_text().strip().encode())
        value = secrets.token_urlsafe(32)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(value)
            path.chmod(0o600)
        except OSError as e:  # read-only disk: links work until the next restart
            log.warning("Could not save %s: %s", path, e)
        return cls(value.encode())

    def token(self, phone: str) -> str:
        mac = hmac.new(self._secret, f"records:{phone}".encode(), hashlib.sha256).digest()
        return base64.urlsafe_b64encode(mac[:18]).decode()

    def person(self, roster: Roster, token: str) -> Person | None:
        """Who a token belongs to, if they may open the records page."""
        if not token:
            return None
        for p in roster.people:
            if p.role in RECORDS_ROLES and hmac.compare_digest(self.token(p.phone), token):
                return p
        return None
