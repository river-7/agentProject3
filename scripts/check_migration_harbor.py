"""WSL-only audit of staging and the offline Harbor oracle. No model client."""
import importlib.util
import json
import os
import shutil
import subprocess as sp
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from run_benchmark import ROOT, HARBOR, stage

OUT = ROOT / "results/quality_checks/ENV-006/harbor"
OUT.mkdir(exist_ok=True, parents=True)
env = {k:v for k,v in os.environ.items()
       if not k.endswith("_API_KEY") and not k.lower().endswith("_proxy") and k not in ("BASH_ENV","ENV")}
env.update(NO_PROXY="*", LITELLM_LOCAL_MODEL_COST_MAP="True")


def inspect_install(log):
    package = Path(importlib.util.find_spec("harbor").origin).parent
    print(package,file=log)
    for path in sorted(package.rglob("*")):
        if not path.is_file() or path.suffix not in (".py",".yaml",".yml"):
            continue
        rel = str(path.relative_to(package))
        if "docker" not in rel and "verifier" not in rel and "trial/" not in rel:
            continue
        lines = path.read_text().splitlines()
        for n,line in enumerate(lines,1):
            if any(t in line for t in ("upload_dir(", "tests_dir", "volumes:", ":/logs",
                                       "self._execute_agent", "self._run_agent", "self._run_verifier")):
                print(rel,n,line.strip(),file=log)


def main():
    job = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ-oracle")
    with tempfile.TemporaryDirectory() as tmp, (OUT/"audit.log").open("w") as log:
        inspect_install(log)
        task = stage(Path(tmp),["ENV-006"])/"ENV-006"
        image = "envrepair-baseline-preflight:env-006"
        files = sorted(str(p.relative_to(task)) for p in task.rglob("*") if p.is_file())
        print("Blind staging",*files,sep="\n",file=log)
        assert not any(any(word in path for word in (".git","solution","metadata","generate.py","healthy.py"))
                       for path in files)
        for path in files:
            if "expected.json" in path or "test_task.py" in path:
                assert path.startswith("tests/")
        history = sp.check_output(["docker","history","--no-trunc",image],text=True)
        print(history,file=log)
        assert not any(w in history for w in ("solve.sh","inject_fault","test_task","expected.json"))
        probe = """set -eu
test ! -e /tests && test ! -e /solution && test ! -S /var/run/docker.sock
hits=$(find / -xdev '(' -name .git -o -name solve.sh -o -name inject_fault.sh -o -name recover_data.py -o -name expected.json -o -name test_task.py -o -name generate.py ')' -print)
echo "$hits"
test -z "$hits"
ls -la /srv/ops /app/instance
"""
        sp.run(["docker","run","--rm","--network","none",image,"sh","-ec",probe],
               stdout=log,stderr=sp.STDOUT,check=True)
        print("Isolation checks passed. Adding private solution only for oracle.",file=log,flush=True)
        shutil.copytree(ROOT/"tasks/ENV-006/solution",task/"solution")
        (task/"solution/solve.sh").chmod(0o755)
        sp.run([str(HARBOR),"run","-a","oracle","-p",str(task),"-n","1","-k","1",
                "--env-file","/dev/null","--jobs-dir",str(OUT),"--job-name",job],
               cwd=tmp,env=env,stdout=log,stderr=sp.STDOUT,check=True,timeout=600)
        [trial] = (OUT/job).glob("ENV-006__*")
        result = json.loads((trial/"result.json").read_text())
        assert not result["exception_info"]
        assert not result["config"]["environment"]["mounts"]
        assert float((trial/"verifier/reward.txt").read_text())==1
        checks = json.loads((trial/"verifier/checks.json").read_text())
        assert len(checks)==151 and all(checks.values())
        print("Harbor oracle passed",trial,file=log)
        print("Harbor oracle passed",trial)


if __name__=="__main__":
    main()
