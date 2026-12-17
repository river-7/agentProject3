"""Private control initialization, never staged for Harbor."""
import json
import sqlite3
from pathlib import Path

db = sqlite3.connect("/app/instance/flaskr.sqlite")
db.executescript(Path("/app/flaskr/schema.sql").read_text())
state = json.loads(Path("/tmp/control.json").read_text())
with db:
    db.executemany("INSERT INTO user VALUES(?,?,?)", state["users"])
    db.executemany("INSERT INTO post VALUES(?,?,?,?,?)", state["posts"])
db.close()
