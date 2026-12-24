"""Append-only local prototype review log. Existing alert rows are never modified.
Only pending live observations can be reviewed. Test records remain test records.
Review decisions do not control hardware or confirm real-world safety.
"""
from contextlib import closing
import csv
import io
import sqlite3
from pathlib import Path

REVIEW_ACTIONS = ("Acknowledged", "Escalated", "Marked false positive", "No action required")
REASON_REQUIRED = frozenset(REVIEW_ACTIONS[1:])
LEGACY_TABLE = "console_event_reviews"
DECISION_TABLE = "console_event_review_decisions"
DDL = """CREATE TABLE IF NOT EXISTS console_event_reviews (
    review_id INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_id INTEGER NOT NULL UNIQUE REFERENCES alerts(alert_id),
    action TEXT NOT NULL CHECK(action IN ('Acknowledged','Marked false positive')),
    note TEXT NOT NULL,
    reviewed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)"""

DECISION_DDL = """CREATE TABLE IF NOT EXISTS console_event_review_decisions (
    review_id INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_id INTEGER NOT NULL UNIQUE REFERENCES alerts(alert_id),
    action TEXT NOT NULL CHECK(action IN ('Acknowledged','Escalated','Marked false positive','No action required')),
    note TEXT NOT NULL,
    reviewed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)"""

def _live_path(path=None):
    import database
    live = Path(database.LIVE_DB).resolve()
    if path is not None and Path(path).resolve() != live:
        raise ValueError("Review is available only for live prototype records.")
    return live

def _has_table(conn, table=LEGACY_TABLE):
    return bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone())


def _tables(conn):
    # All names originate from these static constants, not user input.
    return [table for table in (LEGACY_TABLE, DECISION_TABLE) if _has_table(conn,table)]


def reviews(path=None):
    """Read original two-action reviews and new decisions without migrating them."""
    with closing(sqlite3.connect(_live_path(path), timeout=10)) as conn:
        conn.execute("BEGIN")
        combined={}
        for table in _tables(conn):
            for ident,action,note,stamp in conn.execute(f"SELECT alert_id, action, note, reviewed_at FROM {table}"):
                if ident in combined:
                    raise ValueError(f"Conflicting review records for event #{ident}.")
                combined[ident]=(action,note,stamp)
        return combined


def validate_review(action, note):
    if action not in REVIEW_ACTIONS:
        raise ValueError("Unknown review action.")
    note=note.strip()
    if action in REASON_REQUIRED and not note:
        raise ValueError("A review note is required for this action.")
    if len(note)>1000:
        raise ValueError("Review note must not exceed 1,000 characters.")
    return note


def review_event(alert_id, action, note="", path=None):
    """Write one immutable local review decision; existing reviews remain valid."""
    target=_live_path(path)
    note=validate_review(action,note)
    with closing(sqlite3.connect(target,timeout=10)) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            row=conn.execute("SELECT status FROM alerts WHERE alert_id=?",(int(alert_id),)).fetchone()
            if not row or row[0]!="Pending":
                raise ValueError("This live event is no longer eligible for review.")
            for table in _tables(conn):
                if conn.execute(f"SELECT 1 FROM {table} WHERE alert_id=?",(int(alert_id),)).fetchone():
                    raise ValueError("This event has already been reviewed.")
            conn.execute(DECISION_DDL)
            conn.execute(f"INSERT INTO {DECISION_TABLE}(alert_id, action, note) VALUES (?,?,?)",(int(alert_id),action,note))

def effective_records(records, review_map):
    """Overlay review status only for Live; preserve original evidence in storage."""
    out = []
    for record in records:
        row = list(record)
        if row[0] == "Live" and row[5] == "Pending" and row[1] in review_map:
            row[5] = review_map[row[1]][0]
        out.append(row)
    return out

def review_counts(path=None):
    """Return unreviewed total, unreviewed High, and local escalation flags."""
    with closing(sqlite3.connect(_live_path(path),timeout=10)) as conn:
        conn.execute("BEGIN")
        tables=_tables(conn)
        clause="".join(f" AND NOT EXISTS (SELECT 1 FROM {table} r WHERE r.alert_id=a.alert_id)" for table in tables)
        pending,high=conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(CASE WHEN severity='High' THEN 1 ELSE 0 END),0)"
            " FROM alerts a WHERE status='Pending'"+clause).fetchone()
        escalated=0
        if DECISION_TABLE in tables:
            escalated=conn.execute(f"SELECT COUNT(*) FROM {DECISION_TABLE} d JOIN alerts a ON a.alert_id=d.alert_id WHERE d.action='Escalated' AND a.status='Pending'").fetchone()[0]
        return pending,high,escalated


def pending_counts(path=None):
    """Backward-compatible counts of unreviewed live observations."""
    return review_counts(path)[:2]


def csv_export(raw_records, review_map):
    """Export full original message and review fields; defend spreadsheet formula injection."""
    def safe(value):
        s = "" if value is None else str(value)
        return "'" + s if s.lstrip().startswith(("=", "+", "-", "@")) else s
    from ui_style import myt
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(["Source","Reference","Event","Level","Original status","Review status","Review note",
                     "Reviewed at (MYT)","Recorded at (MYT)","Original message"])
    for src, ident, event, level, message, status, stamp in raw_records:
        info = review_map.get(ident) if src == "Live" and status == "Pending" else None
        values = (src,ident,event,level,status,info[0] if info else status,info[1] if info else "",
                  myt(info[2]) if info else "",myt(stamp),message)
        writer.writerow([safe(x) for x in values])
    return stream.getvalue().encode("utf-8-sig")
