"""Local reminders, to-do list and notes. Everything stays in data/."""
import contextlib
import datetime
import os
import re
import sqlite3
from typing import Optional

from paths import DATA_DIR

_UNITS = {"second": "seconds", "sec": "seconds", "minute": "minutes", "min": "minutes",
          "hour": "hours", "hr": "hours", "day": "days"}


def parse_when(text: str, now: Optional[datetime.datetime] = None) -> Optional[datetime.datetime]:
    """Understand 'in 10 minutes' and 'at 5:30 pm'. Returns None if unclear."""
    now = now or datetime.datetime.now()
    text = text.lower().strip()

    match = re.fullmatch(r"in (\d{1,5}) (second|sec|minute|min|hour|hr|day)s?", text)
    if match:
        return now + datetime.timedelta(**{_UNITS[match.group(2)]: int(match.group(1))})

    match = re.fullmatch(r"at (\d{1,2})(?::(\d{2}))? ?(a\.?m\.?|p\.?m\.?)?", text)
    if not match:
        return None
    hour, minute = int(match.group(1)), int(match.group(2) or 0)
    half = (match.group(3) or "").replace(".", "")
    if half:
        if not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if half == "pm" else 0)
    if hour > 23 or minute > 59:
        return None
    due = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return due if due > now else due + datetime.timedelta(days=1)


class Store:
    def __init__(self, directory: str = DATA_DIR):
        self.directory = directory
        self.db_path = os.path.join(directory, "karen.db")
        self.notes_path = os.path.join(directory, "notes.md")

    @contextlib.contextmanager
    def _db(self):
        # One short-lived connection per call keeps this safe across threads
        os.makedirs(self.directory, mode=0o700, exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                conn.execute("CREATE TABLE IF NOT EXISTS todos "
                             "(id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL, done INTEGER DEFAULT 0)")
                conn.execute("CREATE TABLE IF NOT EXISTS reminders "
                             "(id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL, due TEXT NOT NULL, "
                             "done INTEGER DEFAULT 0)")
                yield conn
        finally:
            conn.close()
            os.chmod(self.db_path, 0o600)

    def add_todo(self, text: str) -> int:
        with self._db() as db:
            return db.execute("INSERT INTO todos (text) VALUES (?)", (text,)).lastrowid

    def todos(self) -> list:
        with self._db() as db:
            return [dict(r) for r in db.execute("SELECT id, text FROM todos WHERE done = 0 ORDER BY id")]

    def complete_todo(self, todo_id: int) -> bool:
        with self._db() as db:
            return db.execute("UPDATE todos SET done = 1 WHERE id = ? AND done = 0", (todo_id,)).rowcount == 1

    def add_reminder(self, text: str, due: datetime.datetime) -> int:
        with self._db() as db:
            return db.execute("INSERT INTO reminders (text, due) VALUES (?, ?)",
                              (text, due.isoformat(timespec="seconds"))).lastrowid

    def reminders(self) -> list:
        with self._db() as db:
            return [dict(r) for r in db.execute("SELECT id, text, due FROM reminders WHERE done = 0 ORDER BY due")]

    def cancel_reminder(self, reminder_id: int) -> bool:
        with self._db() as db:
            return db.execute("UPDATE reminders SET done = 1 WHERE id = ? AND done = 0",
                              (reminder_id,)).rowcount == 1

    def pop_due(self, now: Optional[datetime.datetime] = None) -> list:
        """Return reminders that are due and mark them done."""
        stamp = (now or datetime.datetime.now()).isoformat(timespec="seconds")
        with self._db() as db:
            rows = [dict(r) for r in db.execute(
                "SELECT id, text, due FROM reminders WHERE done = 0 AND due <= ? ORDER BY due", (stamp,))]
            db.executemany("UPDATE reminders SET done = 1 WHERE id = ?", [(r["id"],) for r in rows])
        return rows

    def add_note(self, text: str, now: Optional[datetime.datetime] = None):
        os.makedirs(self.directory, mode=0o700, exist_ok=True)
        stamp = (now or datetime.datetime.now()).strftime("%Y-%m-%d %H:%M")
        with open(self.notes_path, "a", encoding="utf-8") as f:
            f.write(f"- [{stamp}] {text}\n")
        os.chmod(self.notes_path, 0o600)

    def read_notes(self, limit: int = 10) -> str:
        if not os.path.exists(self.notes_path):
            return ""
        with open(self.notes_path, encoding="utf-8") as f:
            return "".join(f.readlines()[-limit:]).strip()
