"""Run all tasks and retain results even if one task fails."""
import json

from verify_task import ROOT, TASKS, verify


def main():
    results = ROOT / "results" / "quality_checks"
    summary = {}
    for name in TASKS:
        try:
            verify(name)
        except Exception as error:
            print(name, "FAIL", error)
        report = json.loads((results / name / "result.json").read_text(encoding="utf8"))
        summary[name] = {
            "passed": report["passed"],
            "seconds": report.get("seconds"),
            "rewards": {key: item["reward"] for key, item in report["stages"].items()},
        }
    (results / "summary.json").write_text(json.dumps(summary, indent=2))
    return int(not all(row["passed"] for row in summary.values()))


if __name__ == "__main__":
    raise SystemExit(main())
