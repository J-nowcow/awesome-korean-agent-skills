#!/usr/bin/env python3
"""Publish reviewed evidence; raw CLI events and unsanitized tool traces stay local."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs/audit"


def load(path):
    return json.loads(path.read_text())


def save(path, data):
    tmp = path.with_suffix(path.suffix + ".new")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    tmp.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch")
    parser.add_argument("selection", type=Path)
    parser.add_argument("runs", type=Path)
    parser.add_argument("judgments", type=Path)
    args = parser.parse_args()
    cases = load(args.selection)
    previous = load(DATA / "cases.json")
    results = load(DATA / "results.json")
    goals = {goal["id"] for goal in load(DATA / "goals.json")}
    by_case = {case["case"]: case for case in cases}
    review = {entry["case"]: entry for entry in load(args.judgments)}
    runs = {mode: load(args.runs / f"{mode}.json") for mode in ("baseline", "guided")}
    if set(by_case) != set(review) or any(set(run.get("answers", {})) != set(by_case) for run in runs.values()):
        raise ValueError("A paired valid output and a judgment are required for each case")
    if any(case["goal"] not in goals for case in cases):
        raise ValueError("Unknown goal in selection")
    if any(run["model"] != runs["baseline"]["model"] for run in runs.values()):
        raise ValueError("Paired sessions used different models")
    if args.batch in results.get("batches", {}) or set(by_case) & {entry["case"] for entry in previous}:
        raise ValueError("Batch or case already recorded")
    results.setdefault("batches", {})[args.batch] = {
        "recordedAt": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "model": runs["baseline"]["model"],
        "runs": {mode: {k: v for k, v in run.items() if k not in {"answers", "model"}}
                 for mode, run in runs.items()},
    }
    for case in cases:
        key = case["case"]
        observation = review[key]
        if observation["status"] not in {"useful", "limited", "failed"}:
            raise ValueError(f"{key}: unsupported trial result")
        if observation["need"] not in {"baseline", "repeat", "uncertain"}:
            raise ValueError(f"{key}: unsupported need rating")
        if not observation.get("finding") or not observation.get("limit"):
            raise ValueError(f"{key}: missing observed outcome or limits")
        pair = {mode: run["answers"][key] for mode, run in runs.items()}
        results["records"].append({
            **observation, "batch": args.batch,
            "executionKind": observation.get("executionKind", "text_agent"),
            "koreanSource": case.get("koreanEvidence") is not None,
            "evidenceStrength": "paired-single-sample",
            "answerDigests": {mode: hashlib.sha256(text.encode()).hexdigest() for mode, text in pair.items()},
            **pair,
        })
    save(DATA / "cases.json", previous + cases)
    save(DATA / "results.json", results)
    subprocess.run([sys.executable, str(ROOT / "audit/inventory.py")], check=True)


if __name__ == "__main__":
    main()
