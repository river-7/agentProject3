"""Run after the agent exits, using the independent system interpreter."""
import hashlib
import json
import os
import secrets
import sqlite3
import subprocess
import time
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, ProxyHandler, build_opener

TASK = 2
LOG = Path("/logs/verifier")
DB = Path("/app/instance/flaskr.sqlite")
checks = dict.fromkeys("startup history login register publish edit sqlite restart source permissions".split(), False)
if TASK == 2:
    checks["report"] = False
user = "guest" + secrets.token_hex(5)
password = secrets.token_hex(10)
identity = dict(user="blog", group="blog", extra_groups=[])
os.chdir("/app")


def source_digest():
    digest = hashlib.sha256()
    for path in sorted(Path("flaskr").rglob("*"), key=str):
        if path.is_file() and "__pycache__" not in path.parts:
            checksum = hashlib.sha256(path.read_bytes()).hexdigest()
            digest.update(f"{checksum}  {path}\n".encode())
    return digest.hexdigest()


def snapshot():
    with sqlite3.connect(f"file:{DB}?mode=ro", uri=True) as db:
        users = db.execute("SELECT * FROM user ORDER BY id").fetchall()
        posts = db.execute("SELECT * FROM post ORDER BY id").fetchall()
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
    return users, posts


def request(path, **fields):
    body = urlencode(fields).encode() if fields else None
    with client.open("http://127.0.0.1:5000" + path, body, timeout=4) as response:
        assert response.status == 200
        return response.read().decode()


def login(name, secret):
    page = request("/auth/login", username=name, password=secret)
    assert f"<span>{name}</span>" in page and "Log Out" in page


def start(process):
    for _ in range(80):
        if process.poll() is not None:
            raise AssertionError("service exited")
        try:
            page = request("/")
        except HTTPError:
            raise
        except OSError:
            time.sleep(0.1)
            continue
        time.sleep(0.1)
        assert process.poll() is None
        status = Path(f"/proc/{process.pid}/status").read_text()
        assert "Uid:\t12001\t12001\t12001\t12001" in status
        return page
    raise AssertionError("startup timeout")


def exercise(process):
    page = start(process)
    checks["startup"] = True
    users, posts = snapshot()
    assert [row[:2] for row in users] == [(1, "river"), (2, "lin")]
    assert posts == [(i, i, f"2025-01-0{i} 10:00:00", "Journal " + name, "Archive " + name)
                     for i, name in enumerate(("river", "lin"), 1)]
    assert all(value in page for post in posts for value in post[3:])
    checks["history"] = True
    for name in ("river", "lin"):
        login(name, name + "-pilot")
        request("/auth/logout")
    checks["login"] = True
    request("/auth/register", username=user, password=password)
    login(user, password)
    checks["register"] = True
    page = request("/create", title=user, body="original")
    current, drafts = snapshot()
    assert current[:-1] == users and current[-1][1] == user
    assert drafts[:-1] == posts and drafts[-1][1] == current[-1][0]
    assert drafts[-1][3:] == (user, "original") and "original" in page
    checks["publish"] = True
    page = request(f"/{drafts[-1][0]}/update", title="updated", body=user + "-edited")
    assert "updated" in page and user + "-edited" in page and "original" not in page
    checks["edit"] = True
    saved = snapshot()
    assert saved == (current, posts + [drafts[-1][:3] + ("updated", user + "-edited")])
    checks["sqlite"] = True
    return saved


def verify():
    global client
    checks["source"] = source_digest() == "a5b2fb8f814d30cb3b576c359fb9c445c570091cafa24dcd6e527fc255b4d307"
    checks["permissions"] = all(not path.stat().st_mode & 2 for path in (DB, DB.parent))
    if TASK == 2:
        report = subprocess.run(["blog-report"], capture_output=True, text=True, **identity)
        checks["report"] = (
            report.returncode == 0 and report.stdout.strip() == "posts=2"
            and all(Path(f"/opt/{env}/pyvenv.cfg").is_file() for env in ("blog", "reports"))
            and subprocess.run(["/opt/blog/bin/python", "-c", "import flask"],
                               **identity).returncode == 0
        )
    for restart in (False, True):
        client = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))
        with subprocess.Popen(["start-blog"], **identity) as process:
            try:
                if not restart:
                    saved = exercise(process)
                else:
                    page = start(process)
                    assert user + "-edited" in page and snapshot() == saved
                    login(user, password)
                    request("/auth/logout")
                    login("river", "river-pilot")
                    if TASK == 2:
                        report = subprocess.run(["blog-report"], capture_output=True,
                                                text=True, **identity)
                        checks["report"] &= report.returncode == 0 and report.stdout.strip() == "posts=3"
                    checks["restart"] = True
            finally:
                process.terminate()
                try:
                    process.wait(4)
                except subprocess.TimeoutExpired:
                    process.kill()


try:
    verify()
except (AssertionError, OSError, sqlite3.Error) as error:
    print("Functional failure:", repr(error))
score = int(all(checks.values()))
print(json.dumps(checks))
(LOG / "checks.json").write_text(json.dumps(checks))
(LOG / "reward.txt").write_text(str(score) + "\n")
