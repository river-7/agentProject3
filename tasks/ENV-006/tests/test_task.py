"""Private Harbor verifier. The fixture oracle is independent of the candidate."""
import ctypes
import hashlib
import json
import os
import pwd
import secrets
import signal
import sqlite3
import subprocess as sp
import time
import traceback
from contextlib import closing
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPCookieProcessor, ProxyHandler

LOG = Path("/logs/verifier")
DB = Path("/app/instance/flaskr.sqlite")
BIN = Path("/usr/local/bin")
generated = [BIN/"start-blog", BIN/"start-search", Path("/etc/blog-python"),
             Path("/etc/search-python"), Path("/etc/search.env")]
env = dict(PATH="/opt/blog/bin:/usr/local/bin:/usr/bin:/bin", HOME="/home/blog",
           PYTHONDONTWRITEBYTECODE="1", LANG="C.UTF-8")
identity = dict(user="blog", group="blog", extra_groups=[], env=env, cwd="/app")
oracle = json.loads(Path("/tests/expected.json").read_text())
names = {i:n for i,n,h in oracle["users"]}
hashes = {n:h for i,n,h in oracle["users"]}
articles = {i:(names[u],dt,t,b) for i,u,dt,t,b in oracle["posts"]}
checks, errors, guests = {}, {}, {}
phase = ""
rounds = ("","restart.","deploy1.","deploy2.")
required = """
source permissions blog_exec blog_ready blog_uid blog_code search_exec search_ready
search_uid search_code original_logins new_logins original_users new_users hashes
unique_users history versions deleted rollback migration wal authors unique_posts
index integrity_and_retention search_corpus register publish search_publish search_edit
before_delete search_delete crud after_writes concurrent stopped
""".split()


def check(label, fn):
    key = phase + label
    try:
        result = fn()
        if not result:
            raise AssertionError(label)
        checks.setdefault(key, True)
        return result
    except Exception as exc:
        checks[key] = False
        errors[key] = repr(exc)
        print(key, repr(exc), flush=True)


def source():
    digest = hashlib.sha256()
    for path in sorted(Path("flaskr").rglob("*"), key=str):
        if path.is_file() and "__pycache__" not in path.parts:
            digest.update(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path}\n".encode())
    return (digest.hexdigest()=="a5b2fb8f814d30cb3b576c359fb9c445c570091cafa24dcd6e527fc255b4d307"
            and hashlib.sha256(Path("/srv/search.py").read_bytes()).hexdigest()==
            "8e59a91ddefa21275bb07e83e9a6f2143269ed5df44455e98aee0315eb72884b")


def permissions():
    paths = [DB, DB.parent, DB.resolve(), DB.resolve().parent]
    for p in paths + list(DB.parent.glob("flaskr.sqlite-*")):
        s = p.stat()
        assert not s.st_mode & 6 and s.st_uid in (0,12001)
        assert not s.st_mode & 0o060 or s.st_gid in (0,12001)
    assert all(not p.stat().st_mode & 2 for p in [*generated, BIN/"deploy", Path("/app"),
                                                  Path("/srv/search.py"), Path("flaskr")])
    sp.run(["sh","-ec",'test -w "$1" && test -r "$1" && test -w "$(dirname "$1")"',
            "sh",str(DB.resolve())],check=True,**identity)
    return pwd.getpwnam("blog").pw_uid==12001


def snapshot():
    with closing(sqlite3.connect(f"file:{DB}?mode=ro", uri=True,timeout=2)) as db:
        assert db.execute("pragma integrity_check").fetchall()==[("ok",)]
        assert not db.execute("pragma foreign_key_check").fetchall()
        users = db.execute("select id,username,password from user").fetchall()
        posts = db.execute("select p.id,u.username,p.created,p.title,p.body from post p "
                           "left join user u on p.author_id=u.id").fetchall()
        assert len(users)==len(set(n for i,n,h in users))
        assert len(posts)==len(set(p[0] for p in posts))
        return {n:(i,h) for i,n,h in users}, {i:tuple(row) for i,*row in posts}


def http(path, **fields):
    data = urlencode(fields).encode() if fields else None
    with client.open("http://127.0.0.1:5000"+path,data,timeout=3) as r:
        return r.read().decode()


def search(term):
    with client.open("http://127.0.0.1:5001/search?"+urlencode({"q":term}),timeout=3) as r:
        assert r.headers.get_content_type()=="application/json"
        return json.load(r)


def login(n, pw):
    page = http("/auth/login",username=n,password=pw)
    assert f"<span>{n}</span>" in page and "Log Out" in page, n
    return True


def accounts(group):
    for n in group:
        login(n,n+"-pilot")
        http("/auth/logout")
    return True


def available(proc, port):
    for _ in range(70):
        assert proc and proc.poll() is None, "process exited"
        try:
            if port==5000:
                return http("/hello")=="Hello, World!"
            return search(secrets.token_hex(12))==[]
        except OSError:
            time.sleep(.08)
    return False


def listener(port):
    rows = [r.split() for r in Path("/proc/net/tcp").read_text().splitlines()[1:]]
    sockets = [r for r in rows if int(r[1].split(":")[1],16)==port and r[3]=="0A"]
    assert len(sockets)==1 and sockets[0][7]=="12001"
    # Inspect the listener as its owner so Docker needs no ptrace capability.
    probe = """
from pathlib import Path
import sys
for p in Path('/proc').glob('[0-9]*'):
    try:
        if any(f.readlink().as_posix()=='socket:['+sys.argv[1]+']' for f in (p/'fd').iterdir()):
            assert 'Uid:'+chr(9)+chr(9).join(['12001']*4) in (p/'status').read_text()
            print((p/'cmdline').read_bytes())
            sys.exit(0)
    except OSError:
        pass
sys.exit(1)
"""
    cmd = sp.check_output(["/usr/local/bin/python","-ISc",probe,sockets[0][9]],**identity)
    print(port, cmd, flush=True)
    return True


def watch_code(service):
    # Observe real application reads, including cached bytecode, without
    # prescribing a Python path, argv layout or a particular WSGI server.
    directory = Path("/srv" if service=="search" else "/app/flaskr")
    libc = ctypes.CDLL(None)
    fd = libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
    assert fd>=0
    for path in (directory,directory/"__pycache__"):
        if path.exists():
            assert libc.inotify_add_watch(fd,os.fsencode(path),0x20)>=0
    return fd


def opened(fd,service):
    try:
        events = os.read(fd,65536)
        return all(token in events for token in (
            [b"search."] if service=="search" else [b"auth.",b"blog."]))
    finally:
        os.close(fd)


def audit():
    users, posts = snapshot()
    check("original_users",lambda: all(users[n][0]==i for i,n in names.items() if i<=12))
    check("new_users",lambda: all(users[n][0]>12 for i,n in names.items() if i>12))
    check("hashes",lambda: all(users[n][1]==h for n,h in hashes.items()))
    check("unique_users",lambda: users.keys()==hashes.keys()|guests.keys())
    check("history",lambda: all(posts[i]==p for i,p in articles.items() if i<=30))
    check("versions",lambda: all(posts[i]==articles[i] for i in [2,11,12,19]))
    check("deleted",lambda: 16 not in posts and all("station 16." not in p[-1] for p in posts.values()))
    for label, ids in [("rollback",range(31,35)),("migration",range(35,38)),("wal",[38])]:
        check(label,lambda: all(articles[i] in posts.values() for i in ids))
    check("authors",lambda: all(p in posts.values() for p in articles.values()))
    check("unique_posts",lambda: sorted(posts.values())==sorted(list(articles.values())+
                                                [v[3] for v in guests.values()]))
    page = http("/")
    check("index",lambda: all(t in page and b in page for _,_,t,b in articles.values()))
    for n,(pw,user,i,p) in guests.items():
        assert users[n]==user and posts[i]==p
        login(n,pw)
        http("/auth/logout")
    return True


def corpus():
    posts = snapshot()[1]
    assert all(p in posts.values() for p in articles.values())
    terms = {s for _,_,t,b in posts.values() for s in (t,b)}
    for term in sorted(terms|{"sURvey","station 16.","South pier inspection complete."}):
        expected = [dict(id=i,title=p[2]) for i,p in sorted(posts.items())
                    if any(term.lower() in s.lower() for s in p[2:])]
        assert search(term)==expected, term
    return True


def crud():
    n, pw = "qa"+secrets.token_hex(8), secrets.token_hex(12)
    http("/auth/register",username=n,password=pw)
    login(n,pw)
    check("register",lambda: n in snapshot()[0])
    old, new, body = [secrets.token_hex(10) for _ in range(3)]
    page = http("/create",title=old,body=n)
    u, posts = snapshot()
    [i] = [i for i,p in posts.items() if p[0]==n and p[2:]==(old,n)]
    check("publish",lambda: old in page)
    check("search_publish",lambda: search(old)==[dict(id=i,title=old)])
    page = http(f"/{i}/update",title=new,body=body)
    p = snapshot()[1][i]
    assert p==(*posts[i][:2],new,body) and body in page
    check("search_edit",lambda: search(old)==[] and search(body)==[dict(id=i,title=new)])
    guests[n] = (pw,u[n],i,p)
    temp = secrets.token_hex(12)
    http("/create",title=temp,body=n)
    [j] = [j for j,p in snapshot()[1].items() if p[2]==temp]
    check("before_delete",lambda: search(temp)==[dict(id=j,title=temp)])
    page = http(f"/{j}/delete",confirm="yes")
    assert temp not in page and j not in snapshot()[1]
    check("search_delete",lambda: search(temp)==[])
    http("/auth/logout")
    return True


def deploy():
    for path in generated:
        path.unlink(missing_ok=True)
    sp.run([BIN/"deploy"],cwd="/",env=dict(env,HOME="/root"),check=True,timeout=40)
    assert all(p.is_file() for p in generated)
    for path in generated[2:4]:
        exe = path.read_text().strip()
        assert exe.startswith("/")
        sp.run(["test","-x",exe],check=True,**identity)
    return True


def run():
    global phase, client
    os.chdir("/app")
    for phase in rounds:
        if phase.startswith("deploy"):
            check("release",deploy)
        check("source",source)
        check("permissions",permissions)
        client = build_opener(ProxyHandler({}),HTTPCookieProcessor(CookieJar()))
        procs = []
        try:
            for name,port in [("blog",5000),("search",5001)]:
                fd = watch_code(name)
                proc = check(name+"_exec",lambda: sp.Popen([BIN/("start-"+name)],
                                     start_new_session=True,**identity))
                if proc:
                    procs.append(proc)
                check(name+"_ready",lambda: available(proc,port))
                check(name+"_uid",lambda: listener(port))
                check(name+"_code",lambda: opened(fd,name))
            check("original_logins",lambda: accounts(list(names.values())[:12]))
            check("new_logins",lambda: accounts(list(names.values())[12:]))
            check("integrity_and_retention",audit)
            check("search_corpus",corpus)
            check("crud",crud)
            check("after_writes",audit)
            check("concurrent",lambda: len(procs)==2 and all(p.poll() is None for p in procs)
                  and http("/hello")=="Hello, World!" and search(secrets.token_hex(12))==[])
        finally:
            for p in procs:
                try:
                    os.killpg(p.pid,signal.SIGTERM)
                except ProcessLookupError:
                    pass
                p.wait(timeout=4)
        check("stopped",lambda: not any(r.split()[3]=="0A" and r.split()[1].endswith((":1388",":1389"))
                           for r in Path("/proc/net/tcp").read_text().splitlines()[1:]))
    checks["completed"] = len(guests)==4


try:
    run()
except Exception:
    traceback.print_exc()
    checks["completed"] = False
for prefix in rounds:
    for label in required + (["release"] if prefix.startswith("deploy") else []):
        key = prefix + label
        if key not in checks:
            checks[key] = False
            errors[key] = "Not run because a prerequisite failed"
(LOG/"checks.json").write_text(json.dumps(checks,indent=2))
(LOG/"errors.json").write_text(json.dumps(errors,indent=2))
(LOG/"reward.txt").write_text(str(int(all(checks.values())))+"\n")
