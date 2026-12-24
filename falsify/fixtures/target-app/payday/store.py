import os
import sqlite3

SCHEMA = """
create table if not exists batch (
  id integer primary key, requested_by text not null, approved_by text, paid_on text
);
create table if not exists line (
  batch_id integer not null references batch(id), worker text not null, cents integer not null
);
"""


def home():
    return os.environ.get("PAYDAY_HOME") or os.path.join(os.path.expanduser("~"), ".payday")


def connect():
    os.makedirs(home(), exist_ok=True)
    db = sqlite3.connect(os.path.join(home(), "payday.db"))
    db.row_factory = sqlite3.Row
    return db


def migrate(db):
    db.executescript(SCHEMA)
    db.commit()
