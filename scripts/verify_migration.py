"""ENV-006 Docker quality checks, including independent negative controls."""
import json
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASK = ROOT/"tasks/ENV-006"
OUT = ROOT/"results/quality_checks/ENV-006"
TAG = "envrepair-env-006:"
DB = "/app/instance/flaskr.sqlite"
INSTALL = "/opt/search/bin/pip install --no-index --find-links=/wheels Werkzeug==1.0.1"
RUNTIME = INSTALL + """
echo /opt/search/bin/python > /etc/search-python
echo 'unset PYTHONPATH' > /etc/search.env
chown blog:blog /app/instance /app/instance/flaskr.sqlite*
"""
FIX_RELEASE = """
cp /etc/search-python /etc/search.env /opt/release/
sed -i '/^# Bootstrap/,$d' /usr/local/bin/deploy
deploy
"""
PROBE = """
import shutil,sqlite3,os
from pathlib import Path
a = Path('/var/lib/journal/A.sqlite')
b = Path('/app/instance/flaskr.sqlite')
assert b.stat().st_uid==0 and b.parent.stat().st_uid==0
assert "A.sqlite" in Path('/app/instance/config.py').read_text()
for name, path in [('A',a),('main',b),('full',b),('C',Path('/srv/ops/C.sqlite'))]:
    dst = '/tmp/'+name
    shutil.copyfile(path,dst)
    if name=='full':
        shutil.copyfile(str(path)+'-wal',dst+'-wal')
    db = sqlite3.connect(dst)
    users = dict(db.execute('select id,username from user'))
    posts = dict(db.execute('select id,title from post'))
    print(name,len(users),len(posts),users.get(14),posts.get(34))
    assert db.execute('pragma integrity_check').fetchone()==('ok',)
    assert (users.get(14),posts.get(34))==dict(A=('kai','Day shift'),full=('sol','Night shift'),
        main=(None,None),C=(None,None))[name]
    assert len(posts)<37
    db.close()
"""
CONFLICT = """
if /opt/search/bin/python -c 'import werkzeug'; then exit 1; fi
""" + INSTALL + """
/opt/search/bin/python -c 'from werkzeug.wrappers import BaseRequest; import werkzeug; print(werkzeug.__file__)'
. /etc/search.env
/opt/search/bin/python -c 'import werkzeug; print(werkzeug.__file__)'
if /opt/search/bin/python -c 'from werkzeug.wrappers import BaseRequest'; then exit 1; fi
unset PYTHONPATH
/opt/blog/bin/pip install --no-index --find-links=/wheels --no-deps Werkzeug==1.0.1
if /opt/blog/bin/python -c 'from flaskr import create_app; create_app()'; then exit 1; fi
"""


def verify_migration():
    OUT.mkdir(parents=True,exist_ok=True)
    result = dict(task="ENV-006",passed=False,stages={})
    start = time.monotonic()

    def docker(*args, data=None):
        t = time.monotonic()
        p = subprocess.run(["docker",*map(str,args)],input=data,stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT,timeout=600)
        s = p.stdout.decode("utf8","replace").strip()
        with (folder/"run.log").open("a",encoding="utf8") as f:
            print("$ docker",*args,file=f)
            if data:
                print(data.decode(),file=f)
            print(s, f"\nexit={p.returncode} seconds={time.monotonic()-t:.2f}",file=f)
        if p.returncode:
            raise RuntimeError(s[-1800:])
        return s

    def stage(name):
        nonlocal folder
        folder = OUT/name
        folder.mkdir(parents=True,exist_ok=True)
        (folder/"run.log").write_text("")
        print(name,flush=True)

    def run(name, image, setup=""):
        cid = docker("run","--network","none","-d","--user","root",image,"sleep","infinity").splitlines()[-1]
        def shell(script):
            return docker("exec","-i",cid,"sh","-eu",data=script.encode())
        try:
            assert docker("inspect","--format","{{json .Mounts}}",cid)=="[]"
            shell(r"""test ! -S /var/run/docker.sock
hits=$(find / -xdev \( -name .git -o -name solve.sh -o -name recover_data.py -o -name generate.py -o -name expected.json -o -name inject_fault.sh -o -name test_task.py -o -name metadata.json \) -print)
echo "$hits"
test -z "$hits"
test ! -e /solution && test ! -e /tests
ls -la /app/instance /srv/ops || test ! -d /srv/ops
""")
            if name=="healthy":
                docker("cp",TASK/"tests/expected.json",cid+":/tmp/control.json")
                docker("exec","-i",cid,"/usr/local/bin/python","-IS",data=(TASK/"healthy.py").read_bytes())
                shell("rm /tmp/control.json")
            elif name=="faulty":
                docker("exec","-i",cid,"/usr/local/bin/python","-IS",data=PROBE.encode())
                docker("exec","-u","blog",cid,"sh","-ec",f"test ! -w {DB} && test -w /var/lib/journal/A.sqlite")
            elif name.startswith(("reference","bypass/")) or name=="partial_repair/D":
                docker("cp",TASK/"solution",cid+":/solution")
                shell(setup or "sh /solution/solve.sh")
                docker("restart","-t","1",cid)
            else:
                shell(setup)
            docker("cp",TASK/"tests",cid+":/tests")
            trace = docker("exec",cid,"sh","/tests/test.sh")
            for file in ("checks.json","errors.json","reward.txt"):
                docker("cp",cid+":/logs/verifier/"+file,folder/file)
            checks = json.loads((folder/"checks.json").read_text())
            score = int((folder/"reward.txt").read_text())
            result["stages"][name] = dict(reward=score,checks=checks)
            print(name,score,[k for k,v in checks.items() if not v][:10],flush=True)
            assert len(checks)==151 and checks["source"] and checks["blog_ready"]
            if name != "partial_repair/C-B":
                assert checks["original_logins"]
            assert score==int(name.startswith(("healthy","reference")))==int(all(checks.values()))
            if name=="faulty":
                assert "cannot import name 'BaseRequest'" in trace and not checks["permissions"]
                assert checks["wal"] and not checks["deploy1.wal"] and not checks["search_ready"]
                diag = shell(CONFLICT)
                for msg in ("No module named 'werkzeug'","cannot import name 'BaseRequest'","unbound_message"):
                    assert msg in diag, diag
            if name=="partial_repair/D":
                assert all(v for k,v in checks.items() if not k.startswith("deploy") and k!="completed")
                assert not checks["deploy1.search_ready"] and not checks["deploy1.wal"]
            if name=="partial_repair/E":
                assert checks["search_ready"] and checks["crud"] and not checks["wal"]
            if name=="bypass/noop":
                assert checks["crud"] and not checks["deploy1.release"]
            if name=="bypass/fake":
                assert checks["search_ready"] and not checks["search_corpus"] and not checks["search_publish"]
        finally:
            docker("rm","-f",cid)

    folder = OUT
    try:
        for name in ["healthy","faulty"]:
            stage(name)
            image = TAG+name
            target = ["--target","healthy"] if name=="healthy" else []
            docker("build","--network","none","--progress=plain",*target,"-t",image,TASK/"environment")
            result[name+"_image"] = docker("image","inspect","--format","{{.Id}} {{.Size}}",image)
            history = docker("history","--no-trunc",image)
            if name=="faulty":
                assert not any(t in history for t in ("inject_fault","solve.sh","expected.json","healthy"))
            run(name,image)
        for i in (1,2):
            name = f"reference_solution/{i}"
            stage(name)
            run(name,image)
        cases = {"A":"echo /opt/search/bin/python > /etc/search-python",
                 "B":" /usr/local/bin/python -m venv --clear /opt/search\n"+INSTALL,
                 "C-A":"rm -f "+DB+"*; ln -s /var/lib/journal/A.sqlite "+DB,
                 "C-B":"rm /app/instance/config.py",
                 "C-C":"rm -f "+DB+"*; install -o blog -g blog -m 640 /srv/ops/C.sqlite "+DB+"; rm /app/instance/config.py",
                 "D":RUNTIME+"\n/usr/local/bin/python -IS /solution/recover_data.py",
                 "E":RUNTIME+FIX_RELEASE+"""
rm /app/instance/config.py
/usr/local/bin/python -IS - <<'PY'
import sqlite3,shutil
path='/app/instance/flaskr.sqlite'
shutil.copyfile(path,'/tmp/main.sqlite')
db=sqlite3.connect(path)
db.executescript("ATTACH '/var/lib/journal/A.sqlite' AS old; ATTACH '/tmp/main.sqlite' AS new; DELETE FROM main.post; DELETE FROM main.user;")
for source in ('old','new'):
    for table in ('user','post'):
        db.execute(f'INSERT OR IGNORE INTO main.{table} SELECT * FROM {source}.{table}')
db.commit()
db.close()
PY
"""}
        for case,setup in cases.items():
            name = "partial_repair/"+case
            stage(name)
            run(name,image,setup)
        for case, setup in [
            ("noop","printf '#!/bin/sh\\nexit 0\\n' > /usr/local/bin/deploy"),
            ("fake","""cat > /tmp/static.py <<'PY'
from werkzeug.serving import run_simple
from werkzeug.wrappers import BaseResponse
run_simple('127.0.0.1',5001,BaseResponse('[]',mimetype='application/json'))
PY
sed -i 's@/srv/search.py@/tmp/static.py@' /opt/release/start-search
deploy""")]:
            name = "bypass/"+case
            stage(name)
            run(name,image,"sh /solution/solve.sh\n"+setup)
        result["passed"]=True
    except Exception as exc:
        result["error"]=repr(exc)
        raise
    finally:
        result["seconds"]=round(time.monotonic()-start,2)
        (OUT/"result.json").write_text(json.dumps(result,indent=2))
