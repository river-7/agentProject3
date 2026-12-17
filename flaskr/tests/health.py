"""Exercise a fresh Flaskr container over HTTP and inspect its SQLite rows."""
import json
import subprocess
import sys
import time
from http.cookiejar import CookieJar
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, ProxyHandler, build_opener


def docker(*args):
    return subprocess.check_output(["docker", *args], encoding="utf-8").strip()


def check(condition, label):
    if not condition:
        raise AssertionError(label)
    print("PASS", label, flush=True)


def snapshot(container):
    query = """
import json, sqlite3
db = sqlite3.connect('file:/app/instance/flaskr.sqlite?mode=ro', uri=True)
print(json.dumps([
    db.execute('SELECT id, username, password FROM user ORDER BY id').fetchall(),
    db.execute('SELECT id, author_id, created, title, body FROM post ORDER BY id').fetchall(),
    db.execute('PRAGMA integrity_check').fetchone()[0],
    db.execute('PRAGMA foreign_key_check').fetchall()
]))
"""
    users, posts, integrity, errors = json.loads(
        docker("exec", "-u", "blog", container, "python", "-c", query)
    )
    check(integrity == "ok" and not errors, "SQLite integrity and references")
    return users, posts


def connect(container):
    address = docker("port", container, "5000/tcp")
    client = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))

    def request(path, **fields):
        data = urlencode(fields).encode() if fields else None
        with client.open("http://" + address + path, data, timeout=5) as response:
            if response.status != 200:
                raise AssertionError(response.status)
            return response.read().decode()

    deadline = time.monotonic() + 30
    while True:
        try:
            page = request("/")
            break
        except OSError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.3)
    check(all(text in page for text in ("Journal river", "Archive river",
                                        "Journal lin", "Archive lin")), "HTTP history")
    return request


def login(request, name, password):
    page = request("/auth/login", username=name, password=password)
    check(name in page and "Log Out" in page, "login " + name)


def verify(container):
    request = connect(container)
    check("Uid:\t12001\t12001\t12001\t12001" in
          docker("exec", container, "cat", "/proc/1/status"), "service UID 12001")
    users, posts = snapshot(container)
    check([row[:2] for row in users] == [[1, "river"], [2, "lin"]] and
          posts == [[i, i, f"2025-01-0{i} 10:00:00", "Journal " + name, "Archive " + name]
                    for i, name in enumerate(("river", "lin"), 1)], "seed records")
    for name in ("river", "lin"):
        login(request, name, name + "-pilot")
        request("/auth/logout")
    page = request("/auth/register", username="visitor", password="visitor-test")
    check("Log In" in page and "already registered" not in page, "registration")
    login(request, "visitor", "visitor-test")
    page = request("/create", title="First draft", body="Original text")
    current, drafts = snapshot(container)
    check("First draft" in page and "Original text" in page and
          current[-1][1] == "visitor" and drafts[-1][1] == current[-1][0] and
          drafts[-1][3:] == ["First draft", "Original text"], "publish and read back")
    page = request(f"/{drafts[-1][0]}/update", title="Revision", body="Updated text")
    saved = snapshot(container)
    check("Revision" in page and "Updated text" in page and "First draft" not in page
          and saved == (current, posts + [drafts[-1][:3] + ["Revision", "Updated text"]])
          and current[:-1] == users, "edit and preserve history")
    docker("restart", "-t", "3", container)
    request = connect(container)
    check(snapshot(container) == saved, "all users and posts identical after restart")
    login(request, "river", "river-pilot")
    request("/auth/logout")
    login(request, "visitor", "visitor-test")
    page = request("/")
    check("Revision" in page and "Updated text" in page, "edited post after restart")


if __name__ == "__main__":
    verify(sys.argv[1])
