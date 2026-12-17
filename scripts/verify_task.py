"""Run isolated healthy, broken and freshly repaired Harbor task containers."""
import argparse
import json
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS = ("ENV-001", "ENV-002", "ENV-003", "ENV-004", "ENV-005", "ENV-006")


def verify(name):
    if name == "ENV-006":
        from verify_migration import verify_migration
        return verify_migration()
    task = ROOT / "tasks" / name
    out = ROOT / "results" / "quality_checks" / name
    out.mkdir(parents=True, exist_ok=True)
    result = {"task": name, "passed": False, "stages": {}}
    summary = out / "result.json"
    summary.write_text(json.dumps(result))
    started = time.monotonic()

    def docker(*args, data=None):
        tick = time.monotonic()
        run = subprocess.run(["docker", *args], input=data, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, timeout=600)
        output = run.stdout.decode("utf-8", errors="replace").strip()
        with (out / "run.log").open("a", encoding="utf-8") as log:
            print("$ docker", *args, file=log)
            print(output, file=log)
            print(f"exit={run.returncode} seconds={time.monotonic()-tick:.2f}", file=log)
        if run.returncode:
            raise RuntimeError(output[-1400:])
        return output

    def evaluate(stage, image):
        cid = docker("run", "-d", "--network", "none", "--user", "root",
                     image, "sleep", "infinity").splitlines()[-1]
        try:
            if stage == "shared_legacy":
                docker("exec", cid, "/opt/blog/bin/pip", "install", "--no-index",
                       "--find-links=/wheels", "--no-deps", "Werkzeug==1.0.1")
            if stage == "repaired":
                docker("exec", "-i", cid, "sh", "-eu", data=(task / "solution/solve.sh").read_bytes())
                docker("restart", "-t", "1", cid)
            docker("exec", cid, "sh", "-ec",
                   "test ! -e /tests && test ! -e /solution && test ! -e /tmp/inject_fault.sh")
            docker("cp", str(task / "tests"), cid + ":/tests")
            trace = docker("exec", cid, "sh", "/tests/test.sh")
            checks = json.loads(docker("exec", cid, "cat", "/logs/verifier/checks.json"))
            reward = int(docker("exec", cid, "cat", "/logs/verifier/reward.txt"))
            result["stages"][stage] = {"reward": reward, "checks": checks}
            expected = set(json.loads((task / "metadata.json").read_text(encoding="utf8"))["acceptance"])
            required_reward = 1
            if stage in ("broken", "shared_legacy"):
                required_reward = 0
                complete = expected
                expected = {"permissions", "source"}
                if name == "ENV-003":
                    expected.update(["startup", "history", "login"])
                if name == "ENV-002":
                    expected.add("report")
                if name == "ENV-004":
                    expected.update(["startup", "river_login", "register"])
                if name == "ENV-005":
                    expected = complete - {"search", "search_restart"}
                signature = {"ENV-001": "No module named 'jinja2'",
                             "ENV-002": "No module named flask",
                             "ENV-003": "attempt to write a readonly database",
                             "ENV-004": "Missing historical user and post: lin",
                             "ENV-005": "cannot import name 'BaseRequest'"}[name]
                if stage == "shared_legacy":
                    expected = {"permissions", "source", "search_source", "search"}
                    signature = "unexpected keyword argument 'unbound_message'"
                if signature not in trace:
                    raise RuntimeError("Unexpected failure signature: " + trace[-900:])
            if reward != required_reward or {k for k, v in checks.items() if v} != expected:
                raise RuntimeError(f"{stage}: {checks}\n{trace[-900:]}")
            print(name, stage, "PASS", checks, flush=True)
        finally:
            docker("rm", "-f", cid)

    (out / "run.log").write_text("")
    try:
        docker("version", "--format", "{{.Server.Version}}")
        tag = "envrepair-" + name.lower()
        for stage in ("healthy", "broken"):
            image = tag + ":" + stage
            target = ["--target", "healthy"] if stage == "healthy" else []
            docker("build", "--progress=plain", *target, "-t", image, str(task / "environment"))
            details = docker("image", "inspect", "--format", "{{.Id}} {{.Size}}", image)
            result[stage + "_image"] = details
            if stage == "broken":
                history = docker("history", "--no-trunc", image)
                if any(token in history for token in ("inject_fault.sh", "solve.sh", "test_task.py")):
                    raise RuntimeError("Private material visible in image history")
            evaluate(stage, image)
        if name == "ENV-005":
            evaluate("shared_legacy", image)
        evaluate("repaired", image)
        result["passed"] = True
    except Exception as error:
        result["error"] = str(error)
        raise
    finally:
        result["seconds"] = round(time.monotonic() - started, 2)
        summary.write_text(json.dumps(result, indent=2), encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("task", choices=TASKS)
    verify(parser.parse_args().task)
