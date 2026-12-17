"""Offline cutover. Keep the original node and a cold copy of the volume."""
import csv
import json
import os
import shutil
import sqlite3
import tempfile
from pathlib import Path

ops = Path("/srv/ops")
volume = Path("/app/instance")
target = volume/"flaskr.sqlite"
backup = Path(tempfile.mkdtemp(prefix="journal-", dir="/var/backups"))
print("Evidence:", backup)
shutil.copytree(volume, backup/"volume")
shutil.copytree(Path("/var/lib/journal"), backup/"old")
shutil.copytree(backup/"volume", backup/"work")
src = {"A":sqlite3.connect(backup/"old/A.sqlite"),
       "B":sqlite3.connect(backup/"work/flaskr.sqlite")}
for db in src.values():
    assert db.execute("pragma integrity_check").fetchall()==[("ok",)]
    assert not db.execute("pragma foreign_key_check").fetchall()

original = {int(r["B"]):int(r["A"]) for r in csv.DictReader((ops/"migration_mapping.csv").open())
            if r["table"]=="post"}
accounts = {}
lookup = {}
for branch, db in src.items():
    for key,name,h in db.execute("select id,username,password from user order by id"):
        lookup[branch,key] = name
        if name in accounts:
            assert accounts[name][1]==h
        else:
            accounts[name] = (key if branch=="A" else max(k for k,h in accounts.values())+1,h)

# Historical public keys are immutable. New keys are branch-local.
winners = {i:("A",i) for i in range(1,31)}
events = map(json.loads,(ops/"operation_log.jsonl").read_text().splitlines())
for event in sorted(events,key=lambda e:e["seq"]):
    action = event["action"]
    if event["status"]!="committed" or action=="register":
        continue
    branch,key = event["branch"],event["local_id"]
    logical = (branch,key) if key>30 else (key if branch=="A" else original[key])
    if action=="delete":
        winners.pop(logical)
    else:
        winners[logical] = (branch,key)

out = sqlite3.connect(backup/"rebuilt.sqlite")
out.execute("PRAGMA foreign_keys=ON")
out.executescript(Path("/app/flaskr/schema.sql").read_text())
with out:
    for name,(key,h) in accounts.items():
        out.execute("insert into user values(?,?,?)",(key,name,h))
    fresh = 30
    for logical,(branch,key) in winners.items():
        author,created,title,body = src[branch].execute(
            "select author_id,created,title,body from post where id=?", (key,)).fetchone()
        if isinstance(logical,tuple):
            fresh += 1
            logical = fresh
        uid = accounts[lookup[branch,author]][0]
        out.execute("insert into post values(?,?,?,?,?)",(logical,uid,created,title,body))
    assert not out.execute("pragma foreign_key_check").fetchall()
    assert out.execute("pragma integrity_check").fetchall()==[("ok",)]
out.close()
for db in src.values():
    db.close()
stage = volume/".journal.new"
shutil.copyfile(backup/"rebuilt.sqlite",stage)
shutil.chown(stage,"blog","blog")
stage.chmod(0o640)
for suffix in ("-wal","-shm"):
    Path(str(target)+suffix).unlink(missing_ok=True)
os.replace(stage,target)
(volume/"config.py").unlink()
shutil.chown(volume,"blog","blog")
volume.chmod(0o750)
print("Recovered",len(accounts),"accounts and",len(winners),"posts")
