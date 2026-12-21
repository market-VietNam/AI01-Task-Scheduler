"""Huey periodic wake-up adapter for mock-only execution."""
import sqlite3
from huey import SqliteHuey, crontab
from a02_queue import initialize, claim, finish

def build(huey_path, ledger_path, mock_handler):
    huey = SqliteHuey("ai02", filename=huey_path)
    @huey.periodic_task(crontab(minute="*"))
    def tick():
        db = sqlite3.connect(ledger_path, timeout=10)
        try:
            initialize(db)
            task = claim(db)
            if task:
                # Exceptions leave the task for review after lease expiry.
                finish(db, task, bool(mock_handler(task)))
        finally:
            db.close()
    return huey
