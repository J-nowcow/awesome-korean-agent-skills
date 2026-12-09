#!/usr/bin/env python3
"""Bind human-reviewed fixture definitions to locally cached, pinned excerpts."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("design", type=Path)
    parser.add_argument("sources", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    rows = {item["id"]: item for item in json.loads((ROOT / "docs/audit/inventory.json").read_text())["rows"]}
    cases = []
    for row, case, goal, index, ranges, ko, fixture, criteria in json.loads(args.design.read_text()):
        folder = args.sources / row
        evidence = json.loads((folder / "source.json").read_text())
        candidate = evidence["candidates"][index-1]
        lines = (folder / candidate["file"]).read_text().splitlines()
        if not all(1 <= start <= stop <= len(lines) for start, stop in ranges):
            raise ValueError(f"{case}: excerpt outside the source")
        excerpt = "\n\n".join("\n".join(lines[a-1:b]) for a, b in ranges)
        cases.append({
            "case": case, "item": rows[row]["name"], "rowId": row, "goal": goal,
            "repo": evidence["repo"], "revision": evidence["revision"], "path": candidate["path"],
            "commitDate": evidence["commitDate"], "license": evidence["license"], "archived": evidence["archived"],
            "ranges": ranges, "sourceFile": candidate["file"], "sourceSha256": candidate["sha256"],
            "sha256": hashlib.sha256(excerpt.encode()).hexdigest(), "koreanEvidence": ko,
            "fixture": fixture, "criteria": criteria,
        })
    args.destination.write_text(json.dumps(cases, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
