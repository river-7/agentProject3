"""Host-only event fixture factory. Run with Python 3.9+."""
import csv
import hashlib
import json
import shutil
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
SCHEMA = (ROOT.parents[1] / "flaskr/source/flaskr/schema.sql").read_text()
OUT = ROOT / "environment/fixtures"
NAMES = "river lin maya theo avi june noa rain jade erin ren alex".split()
TOPICS = "Harbor Forest Lighthouse Orchard Wetland Meadow Lagoon Estuary Trail Canyon".split()


def user(key, name):
    salt = hashlib.sha256(name.encode()).hexdigest()[:16]
    digest = hashlib.pbkdf2_hmac("sha256", (name+"-pilot").encode(), salt.encode(), 120000)
    return key, name, f"pbkdf2:sha256:120000${salt}${digest.hex()}"


def post(key, author, n, title, body):
    return key, author, f"2025-01-{1+n//24:02} {n%24:02}:00:00", title, body


def database(path, users, posts):
    db = sqlite3.connect(path)
    db.executescript(SCHEMA)
    db.execute("PRAGMA foreign_keys=ON")
    db.executemany("INSERT INTO user VALUES(?,?,?)", users)
    db.executemany("INSERT INTO post VALUES(?,?,?,?,?)", posts)
    db.commit()
    return db


def generate():
    OUT.mkdir(parents=True, exist_ok=True)
    (ROOT / "tests").mkdir(exist_ok=True)
    users = [user(i, name) for i, name in enumerate(NAMES, 1)]
    posts = [post(i, (i-1)%12+1, i, TOPICS[i%10]+" survey", f"Field notes from station {i:02}.")
             for i in range(1, 31)]
    database(OUT/"C.sqlite", users, posts[:20]).close()
    # Imported historical key spaces; the migration omitted eight posts.
    um = {i: (i+4)%12+1 for i in range(1, 13)}
    pm = {i: 31-i+8 for i in range(9, 31)}
    with (OUT/"migration_mapping.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["table", "A", "B"])
        for table, mapping in [("user", um), ("post", pm)]:
            writer.writerows((table, a, b) for a, b in mapping.items())
    a = database(OUT/"A.sqlite", users, posts)
    b = database(OUT/"B.sqlite", [(um[i], n, h) for i,n,h in users],
                 [(pm[i], um[u], *rest) for i,u,*rest in posts if i in pm])
    log = []

    def event(branch, action, key, status="committed", **info):
        log.append(dict(seq=len(log)+1, branch=branch, action=action, local_id=key,
                        status=status, **info))

    def write(db, branch, i, name, author, title, body):
        if name:
            uid = 13 if i == 31 else 14
            db.execute("INSERT INTO user VALUES(?,?,?)", user(uid, name))
            event(branch, "register", uid, username=name)
        db.execute("INSERT INTO post VALUES(?,?,?,?,?)",
                   post(i, author, i+(24 if branch=="B" else 48), title, body))
        event(branch, "publish", i)

    def edit(db, branch, key, body):
        db.execute("UPDATE post SET body=? WHERE id=?", (body, key))
        event(branch, "edit", key)

    edit(b, "B", pm[11], "South pier inspection complete.")
    edit(b, "B", pm[12], "Flood gauge replaced.")
    edit(b, "B", pm[19], "Northern boundary corrected.")
    b.execute("DELETE FROM post WHERE id=?", (pm[16],))
    event("B", "delete", pm[16])
    write(b, "B", 31, "iris", 13, "Tide watch", "West jetty closed.")
    write(b, "B", 32, None, um[3], "Harbor survey", "Dredging completed.")
    write(b, "B", 33, None, 13, "Buoy report", "Beacon repaired.")
    b.commit()
    assert b.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
    b.execute("PRAGMA wal_autocheckpoint=0")
    b.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    write(b, "B", 34, "sol", 14, "Night shift", "Lantern inventory confirmed.")
    b.commit()
    edit(a, "A", 11, "South pier reopened after inspection.")
    edit(a, "A", 2, "Trail markers refreshed.")
    event("A", "edit", 12, "aborted", proposed_body="Gauge missing.")
    event("A", "delete", 19, "aborted")
    write(a, "A", 31, "uma", 13, "Tide watch", "East jetty reopened.")
    write(a, "A", 32, None, 4, "Bird count", "Three nesting pairs.")
    write(a, "A", 33, None, 13, "Wind log", "Gusts easing.")
    write(a, "A", 34, "kai", 14, "Day shift", "Radio test successful.")
    a.commit()
    (OUT/"operation_log.jsonl").write_text("".join(json.dumps(e)+"\n" for e in log))
    # Independent editorial ledger in original/public keys plus arbitrary new keys.
    bodies = {2:"Trail markers refreshed.", 11:"South pier reopened after inspection.",
              12:"Flood gauge replaced.", 19:"Northern boundary corrected."}
    final = [(*p[:4], bodies.get(p[0],p[4])) for p in posts if p[0]!=16]
    for db, offset in [(a,0),(b,4)]:
        users.extend([(i+offset//2,n,h) for i,n,h in db.execute("SELECT * FROM user WHERE id>12")])
        for i, name, *rest in db.execute("SELECT p.id,u.username,p.created,p.title,p.body "
                                        "FROM post p JOIN user u ON u.id=p.author_id WHERE p.id>30"):
            final.append((i+offset, next(k for k,n,h in users if n==name), *rest))
    assert len(users)==16 and len(final)==37
    (ROOT/"tests/expected.json").write_text(json.dumps(dict(users=users,posts=final),indent=2))
    a.close()
    with TemporaryDirectory() as tmp:
        main = Path(tmp)/"main"
        shutil.copyfile(OUT/"B.sqlite", main)
        shutil.copyfile(OUT/"B.sqlite-wal", Path(tmp)/"frames")
        b.close()
        shutil.copyfile(main, OUT/"B.sqlite")
        shutil.copyfile(Path(tmp)/"frames", OUT/"B.sqlite-wal")
        for full in (False, True):
            if full:
                shutil.copyfile(Path(tmp)/"frames", Path(tmp)/"main-wal")
            check = sqlite3.connect(main)
            assert check.execute("SELECT count(*) FROM post WHERE id=34").fetchone()[0]==int(full)
            assert check.execute("PRAGMA integrity_check").fetchone()==("ok",)
            check.close()


if __name__ == "__main__":
    generate()
