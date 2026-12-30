"""Where the website saves sign-ins, visits and feedback.

SupabaseStorage talks to Supabase's REST API (https://<project>.supabase.co/rest/v1/<table>):
  - adding rows uses the PUBLIC key (Supabase calls it "publishable" or "anon"). Row level security
    only lets this key INSERT, never read, so a copied public key can't download anyone's data.
  - reading rows (dashboard only) uses the SECRET key ("secret" or "service_role"), which bypasses
    row level security. It lives only in Streamlit secrets on the server, never in the browser or GitHub.

MemoryStorage keeps rows in memory: for trying the app before Supabase is set up, and for tests.
Nothing in it survives a restart.
"""

import hashlib
import hmac
import secrets as random_secrets
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

import pandas as pd
import requests

TABLES = ["sign_ins", "visits", "feedback"]
PAGE_SIZE = 1000


def _headers(key: str) -> dict:
    headers = {"apikey": key, "Content-Type": "application/json"}
    if key.startswith("eyJ"):  # older Supabase keys are JWTs and also go in the Authorization header
        headers["Authorization"] = f"Bearer {key}"
    return headers


class SupabaseStorage:
    saves_permanently = True

    def __init__(self, url: str, public_key: str, secret_key: str | None = None, timeout: int = 15):
        self.url = url.rstrip("/") + "/rest/v1"
        self.public_key = public_key
        self.secret_key = secret_key
        self.timeout = timeout

    def insert(self, table: str, row: dict) -> None:
        if table not in TABLES:
            raise ValueError(f"unknown table {table}")
        # return=minimal: don't ask for the row back, because the public key may not read rows
        response = requests.post(
            f"{self.url}/{table}", json=row, timeout=self.timeout,
            headers=_headers(self.public_key) | {"Prefer": "return=minimal"},
        )
        response.raise_for_status()

    @property
    def can_read(self) -> bool:
        return bool(self.secret_key)

    def fetch(self, table: str) -> pd.DataFrame:
        """All rows of a table (dashboard only; needs the secret key)."""
        if not self.secret_key:
            raise PermissionError("reading data needs the secret key in Streamlit secrets")
        rows, offset = [], 0
        while True:
            response = requests.get(
                f"{self.url}/{table}", timeout=self.timeout, headers=_headers(self.secret_key),
                params={"select": "*", "order": "created_at", "limit": PAGE_SIZE, "offset": offset},
            )
            response.raise_for_status()
            page = response.json()
            rows.extend(page)
            if len(page) < PAGE_SIZE:
                return pd.DataFrame(rows)
            offset += PAGE_SIZE


class MemoryStorage:
    saves_permanently = False
    can_read = True

    def __init__(self):
        self.rows = {table: [] for table in TABLES}

    def insert(self, table: str, row: dict) -> None:
        if table not in TABLES:
            raise ValueError(f"unknown table {table}")
        stamped = {"id": str(uuid.uuid4()), "created_at": datetime.now(timezone.utc).isoformat()} | row
        self.rows[table].append(stamped)

    def fetch(self, table: str) -> pd.DataFrame:
        return pd.DataFrame(self.rows[table])


MEMORY = MemoryStorage()  # one shared copy for the whole app process


def get_storage(secrets: dict):
    """Supabase if its settings are in secrets, otherwise the in-memory store."""
    supabase = secrets.get("supabase", {})
    if supabase.get("url") and supabase.get("public_key"):
        return SupabaseStorage(supabase["url"], supabase["public_key"], supabase.get("secret_key"))
    return MEMORY


# --- accounts (email + password) -------------------------------------------------------------
# Supabase Auth keeps the accounts: it stores passwords only as scrambled hashes and sends the
# "confirm your email" message. AlertMe never stores a password or an email in its own tables.

@dataclass
class AuthResult:
    """What happened. status is one of: signed_in, check_email, already_exists, wrong_password,
    not_confirmed, weak_password, invalid_email, rate_limited, error."""
    status: str
    user_id: str = ""
    email: str = ""
    profile: dict = field(default_factory=dict)


def _error_status(code: int, body: dict) -> str:
    text = " ".join(str(body.get(k, "")) for k in ["error_code", "code", "error", "msg", "message",
                                                     "error_description"]).lower()
    if code == 429 or "rate_limit" in text or "rate limit" in text:
        return "rate_limited"
    if "already" in text or "exists" in text:
        return "already_exists"
    if "not_confirmed" in text or "not confirmed" in text:
        return "not_confirmed"
    if "invalid_credentials" in text or "invalid login" in text or "invalid_grant" in text:
        return "wrong_password"
    if "weak_password" in text or "password" in text:
        return "weak_password"
    if "email" in text:
        return "invalid_email"
    return "error"


def sign_up_result(code: int, body: dict) -> AuthResult:
    """Read Supabase's answer to a sign-up."""
    if code >= 400:
        return AuthResult(_error_status(code, body))
    user = body.get("user", body)
    if user.get("identities") == []:
        # With email confirmation on, Supabase answers an existing email with a dummy user that has
        # no identities (so outsiders can't test which emails have accounts). It sends no email.
        return AuthResult("already_exists")
    status = "signed_in" if body.get("access_token") else "check_email"
    return AuthResult(status, user.get("id", ""), user.get("email", ""), user.get("user_metadata") or {})


def sign_in_result(code: int, body: dict) -> AuthResult:
    """Read Supabase's answer to an email + password sign-in."""
    if code >= 400:
        status = _error_status(code, body)
        return AuthResult(status if status in {"rate_limited", "not_confirmed", "error"} else "wrong_password")
    user = body.get("user") or {}
    if not user.get("id"):
        return AuthResult("error")
    return AuthResult("signed_in", user["id"], user.get("email", ""), user.get("user_metadata") or {})


class SupabaseAuth:
    def __init__(self, url: str, public_key: str, timeout: int = 15):
        self.url = url.rstrip("/") + "/auth/v1"
        self.public_key = public_key
        self.timeout = timeout

    def _post(self, path: str, body: dict) -> tuple[int, dict]:
        try:
            response = requests.post(f"{self.url}/{path}", json=body, timeout=self.timeout,
                                     headers=_headers(self.public_key))
            try:
                return response.status_code, response.json()
            except ValueError:
                return response.status_code, {}
        except requests.RequestException:
            return 599, {}

    def sign_up(self, email: str, password: str, profile: dict) -> AuthResult:
        code, body = self._post("signup", {"email": email, "password": password, "data": profile})
        return sign_up_result(code, body)

    def sign_in(self, email: str, password: str) -> AuthResult:
        code, body = self._post("token?grant_type=password", {"email": email, "password": password})
        return sign_in_result(code, body)


class MemoryAuth:
    """Accounts kept in memory, for tests and for trying the app without Supabase. Accounts are
    ready at once (no email is sent) and vanish when the app restarts."""
    saves_permanently = False

    def __init__(self):
        self.users = {}

    @staticmethod
    def _hash(password: str, salt: bytes) -> bytes:
        return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100_000)

    def sign_up(self, email: str, password: str, profile: dict) -> AuthResult:
        email = email.strip().lower()
        if email in self.users:
            return AuthResult("already_exists")
        salt = random_secrets.token_bytes(16)
        self.users[email] = {"id": str(uuid.uuid4()), "salt": salt, "hash": self._hash(password, salt),
                             "profile": dict(profile)}
        return self.sign_in(email, password)

    def sign_in(self, email: str, password: str) -> AuthResult:
        user = self.users.get(email.strip().lower())
        if not user or not hmac.compare_digest(user["hash"], self._hash(password, user["salt"])):
            return AuthResult("wrong_password")
        return AuthResult("signed_in", user["id"], email.strip().lower(), dict(user["profile"]))


MEMORY_AUTH = MemoryAuth()


def get_auth(secrets: dict):
    """Supabase Auth if Supabase is set up, otherwise in-memory accounts."""
    supabase = secrets.get("supabase", {})
    if supabase.get("url") and supabase.get("public_key"):
        return SupabaseAuth(supabase["url"], supabase["public_key"])
    return MEMORY_AUTH
