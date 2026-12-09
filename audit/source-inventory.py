#!/usr/bin/env python3
"""Publish row-level preflight provenance without publishing downloaded artifacts."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs/audit"


def read(path):
    return json.loads(path.read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path)
    parser.add_argument("--observed-date", required=True)
    args = parser.parse_args()
    inventory = read(DATA / "inventory.json")
    cases = {case["case"]: case for case in read(DATA / "cases.json")}
    blockers = {blocker["rowId"]: blocker for blocker in read(DATA / "results.json").get("blocked", [])}
    rows = []
    for row in inventory["rows"]:
        key = row["id"]
        path = args.sources / key / "source.json"
        details = read(path) if path.is_file() else {}
        if row.get("evidence"):
            case = cases[row["evidence"]]
            entry = {"id": key, "resolution": "evaluated_artifact",
                     **{field: case.get(field) for field in
                        ("repo", "revision", "commitDate", "license", "archived", "path", "sourceUrl", "koreanEvidence")}}
            if "registeredArtifactPointer" in details:
                entry["registeredArtifactPointer"] = details["registeredArtifactPointer"]
        elif key in blockers:
            blocker = blockers[key]
            entry = {"id": key, "resolution": "blocked_artifact", **blocker.get("source", {}),
                     "license": details.get("license"), "archived": details.get("archived"),
                     "reason": blocker["reason"]}
        elif path.is_file():
            source_fields = {field: details.get(field) for field in
                             ("repo", "revision", "commitDate", "license", "archived")}
            entry = {"id": key, "resolution": "candidate_only" if details.get("candidates") else "unresolved",
                     **source_fields, "reason": details.get("reason"),
                     "candidatePaths": [candidate["path"] for candidate in details.get("candidates", [])]}
        else:
            entry = {"id": key, "resolution": "not_inspected"}
        rows.append(entry)
    header = json.dumps({"observedDate": args.observed_date, "rowCount": len(rows)}, indent=2)[:-2]
    entries = ",\n".join("    " + json.dumps(row, ensure_ascii=False) for row in rows)
    (DATA / "sources.json").write_text(f'{header},\n  "rows": [\n{entries}\n  ]\n}}\n')


if __name__ == "__main__":
    main()
