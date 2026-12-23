"""Where the website saves sign-ins, visits and feedback.

SupabaseStorage talks to Supabase's REST API (https://<project>.supabase.co/rest/v1/<table>):
  - adding rows uses the PUBLIC key (Supabase calls it "publishable" or "anon"). Row level security
    only lets this key INSERT, never read, so a copied public key can't download anyone's data.
  - reading rows (dashboard only) uses the SECRET key ("secret" or "service_role"), which bypasses
    row level security. It lives only in Streamlit secrets on the server, never in the browser or GitHub.

MemoryStorage keeps rows in memory: for trying the app before Supabase is set up, and for tests.
Nothing in it survives a restart.
"""

import uuid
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
