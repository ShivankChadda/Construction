"""SQLite storage. This is the source of truth; Google Sheets is a mirror.

All workflow handling is serialized by Bot's lock, so a single connection is
enough at this scale (a few hundred messages a day).
"""

from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from typing import Any, Iterable

from . import clock

SCHEMA = """
CREATE TABLE IF NOT EXISTS counters (
  name TEXT PRIMARY KEY,
  value INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS requisitions (
  id INTEGER PRIMARY KEY,
  req_no TEXT UNIQUE,
  site_code TEXT NOT NULL,
  engineer_phone TEXT NOT NULL,
  engineer_name TEXT NOT NULL,
  entered_by_phone TEXT NOT NULL,
  status TEXT NOT NULL,              -- DRAFT, SUBMITTED, CLOSED, CANCELLED
  source TEXT NOT NULL,              -- text, voice, image
  raw_text TEXT NOT NULL DEFAULT '',
  needed_by TEXT NOT NULL DEFAULT '',
  urgent INTEGER NOT NULL DEFAULT 0,
  media_link TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  submitted_at TEXT,
  reminded_at TEXT
);

CREATE TABLE IF NOT EXISTS req_items (
  id INTEGER PRIMARY KEY,
  requisition_id INTEGER NOT NULL REFERENCES requisitions(id),
  line_no INTEGER NOT NULL,
  ref TEXT,                          -- N17 / K4 / D9, assigned when submitted
  name TEXT NOT NULL,
  item_key TEXT NOT NULL,
  qty REAL NOT NULL,
  unit TEXT NOT NULL,
  spec TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'OPEN',  -- OPEN, IN_SLIP, ORDERED, REJECTED, CANCELLED, SENT, DROPPED, CLOSED
  note TEXT NOT NULL DEFAULT ''         -- logistics remark: "not available at Om (18 Oct)", "already sent by MV X"
);
CREATE INDEX IF NOT EXISTS ix_req_items_ref ON req_items(ref);

CREATE TABLE IF NOT EXISTS slips (
  id INTEGER PRIMARY KEY,
  slip_no TEXT UNIQUE,
  version INTEGER NOT NULL DEFAULT 1,
  status TEXT NOT NULL,              -- DRAFT, PENDING, APPROVED, PARTIAL, REJECTED, CANCELLED
  prepared_by_phone TEXT NOT NULL,
  prepared_by_name TEXT NOT NULL,
  raw_text TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  submitted_at TEXT,
  reminded_at TEXT,
  reminder_count INTEGER NOT NULL DEFAULT 0,
  decided_at TEXT,
  decided_by_phone TEXT,
  decided_by_name TEXT,
  decision_ref TEXT,                 -- WhatsApp message id of the approval
  decision_text TEXT,
  signature TEXT,
  verify_code TEXT,
  pdf_path TEXT,
  drive_link TEXT
);

CREATE TABLE IF NOT EXISTS slip_lines (
  id INTEGER PRIMARY KEY,
  slip_id INTEGER NOT NULL REFERENCES slips(id),
  line_no INTEGER NOT NULL,
  site_code TEXT NOT NULL,
  req_item_id INTEGER REFERENCES req_items(id),
  name TEXT NOT NULL,
  item_key TEXT NOT NULL,
  qty REAL NOT NULL,
  unit TEXT NOT NULL,
  vendor TEXT NOT NULL,
  rate REAL NOT NULL,
  amount REAL NOT NULL,
  requested_qty REAL,
  last_rate REAL,
  last_rate_date TEXT,
  last_vendor TEXT,
  flags TEXT NOT NULL DEFAULT '[]',
  status TEXT NOT NULL DEFAULT 'PENDING',  -- PENDING, APPROVED, REJECTED
  dispatched_at TEXT,
  dispatch_note TEXT,
  closed_at TEXT,                          -- closed at go-live, not tracked further
  closed_note TEXT NOT NULL DEFAULT '',
  received_qty REAL,
  received_at TEXT,
  received_by TEXT,
  action TEXT NOT NULL DEFAULT 'BUY',      -- BUY; or PENDING / SENT / DROP: noted on the list, not for approval
  remark TEXT NOT NULL DEFAULT '',
  last_rate_name TEXT,                     -- the past item the last rate was matched to
  challan_id INTEGER REFERENCES challans(id),
  company TEXT NOT NULL DEFAULT ''          -- code of the company buying it (KEC, KC): decides the indent and the bill
);

-- One signed purchase order per shop, made when a slip is approved. Carries no prices.
CREATE TABLE IF NOT EXISTS challans (
  id INTEGER PRIMARY KEY,
  challan_no TEXT UNIQUE NOT NULL,         -- PS-0007-1
  slip_id INTEGER NOT NULL REFERENCES slips(id),
  vendor TEXT NOT NULL,
  company TEXT NOT NULL DEFAULT '',        -- the buying company: the shop bills this company
  status TEXT NOT NULL DEFAULT 'OPEN',     -- OPEN, PART_BILLED, BILLED, CANCELLED, CLOSED (at go-live)
  signature TEXT,
  verify_code TEXT,
  pdf_path TEXT,
  drive_link TEXT,
  valid_until TEXT,
  created_at TEXT NOT NULL,
  billed_at TEXT
);

-- Shop bills logistics photographs after buying, checked against the challan.
CREATE TABLE IF NOT EXISTS bills (
  id INTEGER PRIMARY KEY,
  bill_ref TEXT UNIQUE,                    -- BL-0001
  challan_id INTEGER REFERENCES challans(id),
  vendor TEXT NOT NULL DEFAULT '',          -- the shop as we know it (the challan's shop when matched)
  printed_vendor TEXT NOT NULL DEFAULT '',  -- the name as printed on the bill
  vendor_bill_no TEXT NOT NULL DEFAULT '',
  bill_date TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL,                    -- DRAFT, RECORDED, CANCELLED
  tax_total REAL NOT NULL DEFAULT 0,
  grand_total REAL NOT NULL DEFAULT 0,
  media TEXT NOT NULL DEFAULT '[]',        -- saved photo paths, JSON list
  unclear TEXT NOT NULL DEFAULT '[]',
  submitted_by TEXT NOT NULL,
  created_at TEXT NOT NULL,
  recorded_at TEXT,
  drive_link TEXT,
  tally_ref TEXT NOT NULL DEFAULT '',      -- Tally voucher number accounts entered it under
  tally_at TEXT,
  buyer TEXT NOT NULL DEFAULT '',          -- who the bill is made out to, as printed
  buyer_gstin TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS bill_lines (
  id INTEGER PRIMARY KEY,
  bill_id INTEGER NOT NULL REFERENCES bills(id),
  line_no INTEGER NOT NULL,
  name TEXT NOT NULL,
  item_key TEXT NOT NULL,
  qty REAL NOT NULL,
  unit TEXT NOT NULL,
  rate REAL NOT NULL,
  amount REAL NOT NULL,
  slip_line_id INTEGER REFERENCES slip_lines(id),
  flags TEXT NOT NULL DEFAULT '[]'
);

-- Past purchase rates: from recorded bills and from Zoho Books.
CREATE TABLE IF NOT EXISTS rate_history (
  id INTEGER PRIMARY KEY,
  source TEXT NOT NULL,                    -- bill, zoho_bill, zoho_item
  ref TEXT NOT NULL,
  name TEXT NOT NULL,
  item_key TEXT NOT NULL,
  unit TEXT NOT NULL DEFAULT '',
  rate REAL NOT NULL,
  vendor TEXT NOT NULL DEFAULT '',
  rate_date TEXT NOT NULL DEFAULT '',
  UNIQUE(source, ref)
);
CREATE INDEX IF NOT EXISTS ix_rate_history_key ON rate_history(item_key);

-- Zoho Books bills already copied into rate_history, so unchanged bills aren't fetched again.
CREATE TABLE IF NOT EXISTS zoho_bills (
  bill_id TEXT PRIMARY KEY,
  last_modified TEXT NOT NULL DEFAULT '',
  synced_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS dispatches (
  id INTEGER PRIMARY KEY,
  dispatch_no TEXT UNIQUE,
  site_code TEXT NOT NULL,
  carrier TEXT NOT NULL DEFAULT '',  -- "Prem, by ship", "Anand Bus AN01F3868"
  note TEXT NOT NULL DEFAULT '',     -- collection point, freight paid or not
  raw_text TEXT NOT NULL DEFAULT '',
  media_link TEXT NOT NULL DEFAULT '',
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'OPEN',  -- DRAFT, OPEN (slip issued, in transit), RECEIVED, CANCELLED, CLOSED (go-live)
  received_at TEXT,
  received_by TEXT,
  reminded_at TEXT,
  vehicle_no TEXT NOT NULL DEFAULT '',  -- AN01F3868
  issued_at TEXT,                       -- when the delivery slip was issued
  signature TEXT,
  verify_code TEXT,
  pdf_path TEXT,
  signed_media TEXT NOT NULL DEFAULT '[]',  -- photos of the slip as signed at site, JSON list
  receipt_note TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS dispatch_items (
  id INTEGER PRIMARY KEY,
  dispatch_id INTEGER NOT NULL REFERENCES dispatches(id),
  line_no INTEGER NOT NULL,
  name TEXT NOT NULL,
  item_key TEXT NOT NULL,
  qty REAL NOT NULL,
  unit TEXT NOT NULL,
  slip_line_id INTEGER REFERENCES slip_lines(id),  -- NULL for things not bought on a slip
  stock_item INTEGER NOT NULL DEFAULT 1,           -- 0 for documents, cards, repaired machines
  received_qty REAL,
  flags TEXT NOT NULL DEFAULT '[]',                -- checks against indents and bills
  remark TEXT NOT NULL DEFAULT ''                  -- what the site wrote: "2 bags torn"
);

CREATE TABLE IF NOT EXISTS outbound (
  wamid TEXT PRIMARY KEY,
  to_phone TEXT NOT NULL,
  kind TEXT NOT NULL,
  entity TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  payload TEXT NOT NULL DEFAULT '',  -- what was sent, so it can be sent again if WhatsApp drops it
  failed_at TEXT,                    -- WhatsApp didn't deliver it (or it was held for a closed 24h window)
  replayed_at TEXT                   -- sent again after the person tapped the template's button
);

CREATE TABLE IF NOT EXISTS processed (
  wamid TEXT PRIMARY KEY,
  at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS conv_state (
  phone TEXT PRIMARY KEY,
  state TEXT NOT NULL,
  data TEXT NOT NULL DEFAULT '{}',
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS stock_ledger (
  id INTEGER PRIMARY KEY,
  site_code TEXT NOT NULL,
  item_key TEXT NOT NULL,
  name TEXT NOT NULL,
  unit TEXT NOT NULL,
  qty REAL NOT NULL,                 -- + received, - used
  kind TEXT NOT NULL,                -- RECEIVED, USED, ADJUST
  ref TEXT NOT NULL DEFAULT '',
  by_phone TEXT NOT NULL DEFAULT '',
  note TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit (
  id INTEGER PRIMARY KEY,
  at TEXT NOT NULL,
  actor TEXT NOT NULL,
  action TEXT NOT NULL,
  entity TEXT NOT NULL DEFAULT '',
  details TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS sync_queue (
  id INTEGER PRIMARY KEY,
  kind TEXT NOT NULL,
  key TEXT NOT NULL,
  attempts INTEGER NOT NULL DEFAULT 0,
  last_error TEXT,
  UNIQUE(kind, key)
);

CREATE TABLE IF NOT EXISTS kv (
  k TEXT PRIMARY KEY,
  v TEXT NOT NULL
);
"""


class DB:
    def __init__(self, path: str | Path):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        if self.path != ":memory:":
            self.conn.execute("PRAGMA journal_mode = WAL")
        self._migrate()
        self.conn.executescript(SCHEMA)
        for sql in self._INDEXES:
            try:
                self.conn.execute(sql)
            except sqlite3.OperationalError:  # a very old table without the column; the lookup is just slower
                pass
        self.lock = threading.RLock()

    # Lookups used by the records page to follow an item from requisition to delivery.
    _INDEXES = (
        "CREATE INDEX IF NOT EXISTS ix_bill_lines_line ON bill_lines(slip_line_id)",
        "CREATE INDEX IF NOT EXISTS ix_dispatch_items_line ON dispatch_items(slip_line_id)",
        "CREATE INDEX IF NOT EXISTS ix_slip_lines_req ON slip_lines(req_item_id)",
        "CREATE INDEX IF NOT EXISTS ix_slip_lines_challan ON slip_lines(challan_id)",
    )

    # Columns added after the first release. CREATE TABLE IF NOT EXISTS leaves old tables alone,
    # so a database from an earlier version gets them here.
    _ADDED_COLUMNS = {
        "req_items": [("note", "TEXT NOT NULL DEFAULT ''")],
        "slip_lines": [("action", "TEXT NOT NULL DEFAULT 'BUY'"), ("remark", "TEXT NOT NULL DEFAULT ''"),
                       ("last_rate_name", "TEXT"), ("challan_id", "INTEGER"), ("company", "TEXT NOT NULL DEFAULT ''"),
                       ("closed_at", "TEXT"), ("closed_note", "TEXT NOT NULL DEFAULT ''")],
        "challans": [("company", "TEXT NOT NULL DEFAULT ''")],
        "bills": [("tally_ref", "TEXT NOT NULL DEFAULT ''"), ("tally_at", "TEXT"), ("buyer", "TEXT NOT NULL DEFAULT ''"),
                  ("buyer_gstin", "TEXT NOT NULL DEFAULT ''")],
        "dispatches": [("vehicle_no", "TEXT NOT NULL DEFAULT ''"), ("issued_at", "TEXT"), ("signature", "TEXT"),
                       ("verify_code", "TEXT"), ("pdf_path", "TEXT"), ("signed_media", "TEXT NOT NULL DEFAULT '[]'"),
                       ("receipt_note", "TEXT NOT NULL DEFAULT ''")],
        "dispatch_items": [("flags", "TEXT NOT NULL DEFAULT '[]'"), ("remark", "TEXT NOT NULL DEFAULT ''")],
        "outbound": [("payload", "TEXT NOT NULL DEFAULT ''"), ("failed_at", "TEXT"), ("replayed_at", "TEXT")],
    }

    def _migrate(self) -> None:
        for table, cols in self._ADDED_COLUMNS.items():
            have = {r[1] for r in self.conn.execute(f"PRAGMA table_info({table})")}
            if not have:
                continue  # new database: SCHEMA creates the table with every column
            for name, decl in cols:
                if name not in have:
                    self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {decl}")

    # ---- basics ----
    def q(self, sql: str, params: Iterable[Any] = ()) -> list[sqlite3.Row]:
        with self.lock:
            return self.conn.execute(sql, tuple(params)).fetchall()

    def one(self, sql: str, params: Iterable[Any] = ()) -> sqlite3.Row | None:
        with self.lock:
            return self.conn.execute(sql, tuple(params)).fetchone()

    def run(self, sql: str, params: Iterable[Any] = ()) -> int:
        with self.lock:
            cur = self.conn.execute(sql, tuple(params))
            return cur.lastrowid or cur.rowcount

    def transaction(self):
        return _Tx(self)

    def next_counter(self, name: str) -> int:
        with self.lock:
            self.conn.execute(
                "INSERT INTO counters(name, value) VALUES (?, 1) "
                "ON CONFLICT(name) DO UPDATE SET value = value + 1",
                (name,),
            )
            return self.conn.execute("SELECT value FROM counters WHERE name = ?", (name,)).fetchone()[0]

    # ---- message bookkeeping ----
    def mark_processed(self, wamid: str) -> bool:
        """Return False when this WhatsApp message was already handled (Meta retries)."""
        with self.lock:
            try:
                self.conn.execute("INSERT INTO processed(wamid, at) VALUES (?, ?)", (wamid, clock.now_iso()))
                return True
            except sqlite3.IntegrityError:
                return False

    def record_outbound(self, wamid: str, to_phone: str, kind: str, entity: str = "", payload: str = "",
                        failed: bool = False) -> None:
        if not wamid:
            return
        now = clock.now_iso()
        self.run(
            "INSERT OR REPLACE INTO outbound(wamid, to_phone, kind, entity, created_at, payload, failed_at) "
            "VALUES (?,?,?,?,?,?,?)",
            (wamid, to_phone, kind, entity, now, payload, now if failed else None),
        )

    def outbound(self, wamid: str) -> sqlite3.Row | None:
        return self.one("SELECT * FROM outbound WHERE wamid = ?", (wamid,))

    # ---- conversation state ----
    def get_state(self, phone: str) -> tuple[str, dict]:
        row = self.one("SELECT state, data FROM conv_state WHERE phone = ?", (phone,))
        return (row["state"], json.loads(row["data"])) if row else ("", {})

    def set_state(self, phone: str, state: str, data: dict | None = None) -> None:
        if not state:
            self.run("DELETE FROM conv_state WHERE phone = ?", (phone,))
            return
        self.run(
            "INSERT OR REPLACE INTO conv_state(phone, state, data, updated_at) VALUES (?,?,?,?)",
            (phone, state, json.dumps(data or {}), clock.now_iso()),
        )

    # ---- audit ----
    def audit(self, actor: str, action: str, entity: str = "", **details: Any) -> int:
        return self.run(
            "INSERT INTO audit(at, actor, action, entity, details) VALUES (?,?,?,?,?)",
            (clock.now_iso(), actor, action, entity, json.dumps(details, ensure_ascii=False, default=str)),
        )

    # ---- key/value ----
    def kv_get(self, k: str, default: str = "") -> str:
        row = self.one("SELECT v FROM kv WHERE k = ?", (k,))
        return row["v"] if row else default

    def kv_set(self, k: str, v: str) -> None:
        self.run("INSERT OR REPLACE INTO kv(k, v) VALUES (?, ?)", (k, v))

    def backup_to(self, dest: str | Path) -> None:
        Path(dest).parent.mkdir(parents=True, exist_ok=True)
        with self.lock:
            target = sqlite3.connect(str(dest))
            try:
                self.conn.backup(target)
            finally:
                target.close()


class _Tx:
    def __init__(self, db: DB):
        self.db = db

    def __enter__(self):
        self.db.lock.acquire()
        self.db.conn.execute("BEGIN")
        return self.db

    def __exit__(self, exc_type, exc, tb):
        try:
            self.db.conn.execute("ROLLBACK" if exc_type else "COMMIT")
        finally:
            self.db.lock.release()
        return False
