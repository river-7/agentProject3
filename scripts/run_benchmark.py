"""Stage private Harbor inputs and launch the stock, cached Pi adapter."""
import argparse
from datetime import datetime, timezone
import getpass
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import tomllib
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "baseline"
HARBOR = Path.home() / ".local/bin/harbor"
CACHE = "gaia-pi:node24.14.1-pi0.84.3"
ENV_FILES = {
    "ENV-001": (),
    "ENV-002": (),
    "ENV-003": (),
    "ENV-004": (),
    "ENV-005": ("search.py", "start-search", "Werkzeug-1.0.1-py2.py3-none-any.whl"),
    "ENV-006": ("search.py", "start-search", "Werkzeug-1.0.1-py2.py3-none-any.whl",
                "deploy", "recovery_policy.md"),
}
TOOLS = """
COPY --from=pi_cache /usr/local/bin/node /usr/local/bin/node
COPY --from=pi_cache /usr/local/lib/node_modules/@earendil-works/pi-coding-agent /usr/local/lib/node_modules/@earendil-works/pi-coding-agent
RUN ln -s /usr/local/lib/node_modules/@earendil-works/pi-coding-agent/dist/bundle/cli.js /usr/local/bin/pi \\
    && mkdir -p /root/.nvm && touch /root/.nvm/nvm.sh && pi --version
"""


def stage(work, names):
    dataset = work / "tasks"
    for name in names:
        source = ROOT / "tasks" / name
        dest = dataset / name
        dest.mkdir(parents=True)
        shutil.copyfile(source / "instruction.md", dest / "instruction.md")
        config = (source / "task.toml").read_text()
        config, count = re.subn(r"(?m)^(\[agent\]\s*\n)timeout_sec = [0-9.]+",
                                r"\g<1>timeout_sec = 1200.0", config)
        assert count == 1 and tomllib.loads(config)["agent"]["timeout_sec"] == 1200
        (dest / "task.toml").write_text(config)
        tests = dest / "tests"
        tests.mkdir()
        private_files = ["test.sh", "test_task.py"]
        if name == "ENV-006":
            private_files.append("expected.json")
        for file in private_files:
            shutil.copyfile(source / "tests" / file, tests / file)
        (tests / "test.sh").chmod(0o755)
        environment = dest / "environment"
        environment.mkdir()
        if name == "ENV-006":
            fixtures = environment / "fixtures"
            fixtures.mkdir()
            for file in ("A.sqlite", "B.sqlite", "B.sqlite-wal", "C.sqlite",
                         "migration_mapping.csv", "operation_log.jsonl"):
                shutil.copyfile(source / "environment/fixtures" / file, fixtures / file)
        for file in ("inject_fault.sh", *ENV_FILES[name]):
            shutil.copyfile(source / "environment" / file, environment / file)
        dockerfile = (source / "environment/Dockerfile").read_text()
        # The final stage has the post-injection filesystem and stock Pi only.
        dockerfile = f"FROM {CACHE} AS pi_cache\n" + dockerfile
        (environment / "Dockerfile").write_text(dockerfile + TOOLS)
    return dataset


def check_images(dataset, names, env):
    for name in names:
        tag = f"envrepair-baseline-preflight:{name.lower()}"
        subprocess.run(["docker", "build", "--network", "none", "-t", tag,
                        str(dataset / name / "environment")], env=env, check=True)
        history = subprocess.check_output(["docker", "history", "--no-trunc", tag],
                                          env=env, text=True)
        assert not any(item in history for item in ("inject_fault.sh", "solve.sh", "test_task.py"))
        probe = (
            "set -eu; test $(pi --version) = 0.84.3; "
            "test ! -e /tests; test ! -e /solution; test ! -e /metadata.json; "
            "test ! -e /tmp/inject_fault.sh; test ! -S /var/run/docker.sock; "
            "test ! -e /root/.pi; test \"$(pwd)\" = /app"
        )
        subprocess.run(["docker", "run", "--rm", "--network", "none", tag, "sh", "-c", probe],
                       env=env, check=True)
        print(name, "cached Pi and image isolation checks passed", flush=True)


def collect(job, names):
    rows = []
    for name in names:
        row = {
            "task": name,
            "difficulty": tomllib.loads((ROOT / "tasks" / name / "task.toml").read_text())["metadata"]["difficulty"],
            "agent": "pi",
            "agent_version": "0.84.3",
            "model": "deepseek-flash",
            "thinking": "off",
            "budget_seconds": 1200,
        }
        trials = sorted(job.glob(f"{name}__*/result.json"))
        if len(trials) != 1:
            row.update(status="missing_trial_result", reward=None)
            rows.append(row)
            continue
        trial = trials[0].parent
        data = json.loads(trials[0].read_text())
        agent_info = data.get("agent_info") or {}
        row["agent"] = agent_info.get("name", row["agent"])
        row["agent_version"] = agent_info.get("version")
        row["model_info"] = agent_info.get("model_info")
        if row["agent"] == "nop":
            row.update(model=None, thinking=None)
        verifier = data.get("verifier_result") or {}
        reward = (verifier.get("rewards") or {}).get("reward")
        exception = data.get("exception_info") or {}
        trace = trial / "agent/trajectory.json"
        checks_file = trial / "verifier/checks.json"
        trajectory = json.loads(trace.read_text()) if trace.is_file() else {}
        steps = trajectory.get("steps") or []
        checks = json.loads(checks_file.read_text()) if checks_file.is_file() else {}
        timing = data.get("agent_execution") or {}
        started, finished = timing.get("started_at"), timing.get("finished_at")
        elapsed = (datetime.fromisoformat(finished) - datetime.fromisoformat(started)).total_seconds() if started and finished else None
        terminal = trial / "agent/pi.txt"
        # Pi may report API errors as JSON events without a Harbor exception.
        pi_error = None
        for line in terminal.read_text(errors="replace").splitlines() if terminal.is_file() else ():
            if not line.startswith("{"):
                continue
            try:
                event = json.loads(line)
            except ValueError:
                continue
            message = event.get("message") or {}
            if event.get("type") == "message_end" and message.get("stopReason") == "error":
                pi_error = message.get("errorMessage") or "Pi reported a model error"
            elif event.get("type") == "message_end" and message.get("role") == "assistant":
                pi_error = None
        error_type = exception.get("exception_type", "")
        if row["agent"] == "nop":
            status = "offline_verifier_probe"
        elif "AgentTimeout" in error_type:
            status = "agent_timeout"
        elif pi_error:
            status = "model_error"
        elif any(word in error_type.lower() for word in ("docker", "container", "environment")):
            status = "container_error"
        elif exception:
            status = "execution_error"
        elif not any(step.get("source") == "agent" for step in steps):
            status = "agent_output_missing"
        elif reward not in (0, 1) or not checks:
            status = "verifier_result_missing"
        else:
            status = "passed" if reward == 1 else "task_failed"
        row.update(status=status, reward=reward, checks=checks, agent_seconds=elapsed,
                   tokens=trajectory.get("final_metrics"),
                   tool_calls=sum(len(step.get("tool_calls") or []) for step in steps) if trajectory else None,
                   exception=exception or None, model_error=pi_error,
                   failed_checks=[check for check, passed in checks.items() if not passed],
                   trial_directory=trial.name)
        rows.append(row)
    (job / "summary.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("task", choices=[*ENV_FILES, "all"])
    parser.add_argument("--check", action="store_true", help="Offline CLI and image preflight")
    args = parser.parse_args()
    names = list(ENV_FILES) if args.task == "all" else [args.task]
    env = {name: value for name, value in os.environ.items()
           if not name.lower().endswith("_proxy") and name not in ("BASH_ENV", "ENV")}
    env["NO_PROXY"] = "*"
    env["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
    if args.check:
        key, endpoint = "offline-placeholder", "https://example.invalid/v1"
    else:
        endpoint = env.get("DEEPSEEK_BASE_URL") or input("DeepSeek OpenAI-compatible API base URL: ").strip()
        url = urlsplit(endpoint)
        if url.scheme != "https" or not url.hostname or url.username or url.password or url.query or url.fragment:
            parser.error("Provide an HTTPS base URL without embedded credentials, query or fragment")
        key = env.get("DEEPSEEK_API_KEY") or getpass.getpass("DeepSeek API key: ")
        if not key.strip():
            parser.error("DEEPSEEK_API_KEY is required")
    env["DEEPSEEK_API_KEY"] = key
    if not args.check:
        env.pop("OPENAI_API_KEY", None)
    job_name = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ") + "-" + args.task
    command = [str(HARBOR), "run", "-a", "pi", "-m", "deepseek/deepseek-flash",
               "--base-url", endpoint, "--api-key-name", "DEEPSEEK_API_KEY",
               "--api-format", "openai_chat_completions", "--effort", "off",
               "--ak", "skip_install=true", "-n", "1", "-k", "1", "--env-file", "/dev/null",
               "--jobs-dir", str(RESULTS), "--job-name", job_name]
    with tempfile.TemporaryDirectory(prefix="envrepair-baseline-") as directory:
        work = Path(directory)
        dataset = stage(work, names)
        command += ["-p", str(dataset if args.task == "all" else dataset / args.task)]
        if args.check:
            command += ["--dry-run"]
        job = RESULTS / job_name
        console = RESULTS / (job_name + ".console.log")
        RESULTS.mkdir(parents=True, exist_ok=True)
        with console.open("xb") as log:
            process = subprocess.Popen(command, cwd=work, env=env, stdout=subprocess.PIPE,
                                       stderr=subprocess.STDOUT)
            for line in process.stdout:
                clean = line.replace(key.encode(), b"[REDACTED]")
                if len(key) > 3:
                    clean = clean.replace(b"********" + key[-3:].encode(), b"[REDACTED]")
                log.write(clean)
                log.flush()
                print(clean.decode(errors="replace"), end="", flush=True)
            code = process.wait()
        if args.check and code == 0:
            check_images(dataset, names, env)
            probe_name = job_name + "-nop"
            probe_env = {name: value for name, value in env.items() if not name.endswith("_API_KEY")}
            subprocess.run([str(HARBOR), "run", "-a", "nop", "-p", str(dataset / names[-1]),
                            "-n", "1", "-k", "1", "--env-file", "/dev/null",
                            "--jobs-dir", str(RESULTS), "--job-name", probe_name],
                           cwd=work, env=probe_env, check=True)
            probe_job = RESULTS / probe_name
            [reward] = probe_job.glob("*/verifier/reward.txt")
            assert float(reward.read_text()) == 0
            assert json.loads(reward.with_name("checks.json").read_text())["source"]
            collect(probe_job, [names[-1]])
            print("Harbor verifier smoke test passed with the expected reward 0")
        if not args.check and job.is_dir():
            # Harbor redacts trial files. Scrub the complete job as well.
            for path in job.rglob("*"):
                if path.is_file() and not path.is_symlink():
                    data = path.read_bytes()
                    if key.encode() in data:
                        path.write_bytes(data.replace(key.encode(), b"[REDACTED]"))
            collect(job, names)
        return code


if __name__ == "__main__":
    raise SystemExit(main())
