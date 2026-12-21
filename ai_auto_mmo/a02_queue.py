"""Durable mock queue. One dispatcher; no external side effects."""
import sqlite3
import uuid
import time

def initialize(db):
    db.execute("""CREATE TABLE IF NOT EXISTS jobs (
      id TEXT PRIMARY KEY, store TEXT NOT NULL, idem TEXT NOT NULL,
      state TEXT NOT NULL DEFAULT 'queued', attempts INTEGER NOT NULL DEFAULT 0,
      ready REAL NOT NULL DEFAULT 0, lease REAL NOT NULL DEFAULT 0,
      token TEXT, UNIQUE(store,idem))""")
    db.commit()

def enqueue(db, store, idem):
    if not store or not idem:
        raise ValueError("Missing identity")
    with db:
        db.execute("INSERT OR IGNORE INTO jobs(id,store,idem) VALUES (?,?,?)",
                   (str(uuid.uuid4()),store,idem))
        return db.execute("SELECT id FROM jobs WHERE store=? AND idem=?", (store,idem)).fetchone()[0]

def claim(db, now=None):
    now = time.time() if now is None else now
    db.execute("BEGIN IMMEDIATE")
    try:
        db.execute("UPDATE jobs SET state='review',token=NULL WHERE state='running' AND lease<=?", (now,))
        if db.execute("SELECT 1 FROM jobs WHERE state='running'").fetchone():
            db.commit()
            return None
        row = db.execute("SELECT id,store FROM jobs WHERE state='queued' AND ready<=? ORDER BY ready,rowid LIMIT 1", (now,)).fetchone()
        if not row:
            db.commit()
            return None
        token = str(uuid.uuid4())
        db.execute("UPDATE jobs SET state='running',attempts=attempts+1,lease=?,token=? WHERE id=?", (now+60,token,row[0]))
        db.commit()
        return {"task_id":row[0],"store_id":row[1],"attempt_id":token}
    except BaseException:
        db.rollback()
        raise

def finish(db, task, success, now=None):
    now = time.time() if now is None else now
    with db:
        cursor = db.execute("""UPDATE jobs SET state=CASE WHEN ? THEN 'done'
          WHEN attempts>=3 THEN 'failed' ELSE 'queued' END,
          ready=?+10*attempts, token=NULL WHERE id=? AND store=? AND token=?
          AND state='running' AND lease>?""",
          (int(success),now,task["task_id"],task["store_id"],task["attempt_id"],now))
        return cursor.rowcount == 1
