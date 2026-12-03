"""Minimal local operator authentication and session handling."""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import threading
import time
from dataclasses import dataclass

SESSION_TTL_S = 1800
MAX_LOGIN_FAILURES = 5
LOGIN_WINDOW_S = 60


class AuthError(PermissionError):
    pass


@dataclass(frozen=True)
class Session:
    session_id: str
    role: str
    expires_at: float
    actor_id: str


def _derive_actor_id(role: str, token: str) -> str:
    """Create a non-secret pseudonymous actor ID distinct from Bearer tokens and credentials."""
    digest = hashlib.sha256(f"{role}:{token}".encode("utf-8")).hexdigest()[:8]
    return f"local-{role}-{digest}"


class AuthManager:
    """Token-based local auth. Operator token is never returned to clients."""

    def __init__(self, operator_token: str | None = None, viewer_token: str | None = None):
        self.operator_token = operator_token if operator_token is not None else os.environ.get("ORDER_DESK_OPERATOR_TOKEN", "")
        self.viewer_token = viewer_token if viewer_token is not None else os.environ.get("ORDER_DESK_VIEWER_TOKEN", "")
        self._sessions: dict[str, Session] = {}
        self._failures: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def configured(self) -> bool:
        return len(self.operator_token) >= 32

    def verify_token(self, token: str) -> str | None:
        if not isinstance(token, str) or not token:
            return None
        if self.configured() and hmac.compare_digest(token, self.operator_token):
            return "operator"
        if self.viewer_token and hmac.compare_digest(token, self.viewer_token):
            return "viewer"
        return None

    def redact(self, text: str) -> str:
        out = str(text or "")
        for sid in list(self._sessions.keys()):
            if sid and sid in out:
                out = out.replace(sid, "[REDACTED_SESSION]")
        for secret_val in (self.operator_token, self.viewer_token):
            if secret_val and len(secret_val) >= 8 and secret_val in out:
                out = out.replace(secret_val, "[REDACTED_TOKEN]")
        return out

    def login(self, token: str, client: str) -> Session:
        with self._lock:
            now = time.monotonic()
            recent = [t for t in self._failures.get(client, []) if now - t < LOGIN_WINDOW_S]
            if len(recent) >= MAX_LOGIN_FAILURES:
                raise AuthError("LOGIN_RATE_LIMITED")
            role = self.verify_token(token)
            if role is None:
                self._failures[client] = recent + [now]
                raise AuthError("INVALID_CREDENTIALS")
            self._failures.pop(client, None)
            session = Session(secrets.token_urlsafe(32), role, time.monotonic() + SESSION_TTL_S,
                              _derive_actor_id(role, token))
            self._sessions[session.session_id] = session
            return session

    def resolve_session(self, session_id: str, required_role: str = "viewer") -> Session:
        with self._lock:
            session = self._sessions.get(session_id or "")
            if not session or session.expires_at <= time.monotonic():
                if session:
                    self._sessions.pop(session.session_id, None)
                raise AuthError("SESSION_INVALID")
            if required_role == "operator" and session.role != "operator":
                raise AuthError("FORBIDDEN")
            return session

    def logout(self, session_id: str) -> None:
        with self._lock:
            self._sessions.pop(session_id, None)
