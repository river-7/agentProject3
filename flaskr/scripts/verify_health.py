"""Build and verify the Flaskr baseline in disposable containers."""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
IMAGE = "envrepair-flaskr:healthy"


def record(filename, *command):
    with (RESULTS / filename).open("w", encoding="utf-8") as log:
        print("$", *command, file=log, flush=True)
        start = time.monotonic()
        result = subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
        status = f"{filename} exit={result.returncode} seconds={time.monotonic()-start:.2f}"
        print(status, file=log)
        print(status, flush=True)
    if result.returncode:
        print((RESULTS / filename).read_text(encoding="utf-8", errors="replace")[-1600:])
        result.check_returncode()


def main():
    RESULTS.mkdir(exist_ok=True)
    record("build.log", "docker", "build", "--progress=plain", "--no-cache",
           "-t", IMAGE, ".")
    record("image.log", "docker", "image", "inspect", "--format",
           "{{.Id}} bytes={{.Size}} {{.Os}}/{{.Architecture}}", IMAGE)
    run = ["docker", "run", "--rm", IMAGE]
    record("dependencies.log", *run, "sh", "-ec",
           "python -V && pip check && pip list --format=freeze")
    record("official.log", *run, "python", "-m", "pytest", "-p", "no:cacheprovider", "-v")
    container = subprocess.check_output(
        ["docker", "run", "-d", "-p", "127.0.0.1::5000", IMAGE], text=True
    ).strip()
    try:
        record("integration.log", sys.executable, "tests/health.py", container)
    finally:
        try:
            record("service.log", "docker", "logs", container)
        finally:
            subprocess.run(["docker", "rm", "-f", container], check=True)


if __name__ == "__main__":
    main()
