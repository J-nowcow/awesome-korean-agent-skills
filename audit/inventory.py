#!/usr/bin/env python3
"""Build the row-level catalog snapshot and deterministic continuation queue."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/audit"
LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)]+)\)")
KINDS = {"Agents": "agent", "Skills": "skill", "Commands": "command", "Hooks": "hook"}
REPO_KINDS = {"guides": "guide", "frameworks": "framework", "collections": "collection"}
LANGUAGE = {"한국어": "ko", "영+한": "en-ko", "다국어(KO)": "multi-ko", "영어": "en"}
NEXT = ["frontend-code-review", "testing-patterns", "prd-to-onepager", "fluent-korean",
        "note-organizer", "skill-scout", "you-check-i-build"]
PRIORITY = ["code-review", "testing", "office-docs", "korean-writing", "debugging",
            "project-init", "git-workflow", "documentation", "guides", "utilities"]


def artifact_kind(category, section, name, description):
    if category == "guides":
        if "데이터셋" in description:
            return "dataset"
        if "큐레이션 디렉토리" in description:
            return "collection"
        return "guide"
    kind = KINDS.get(section, REPO_KINDS.get(category, "utility"))
    if kind in {"framework", "collection"}:
        return kind
    if re.search(r"(?:\bmcp\b|MCP 서버)", name + " " + description, re.I):
        return "mcp"
    if category == "frameworks" and "프레임워크" in description and section == "Agents":
        return "framework"
    if category == "collections" and re.search(r"스킬 (?:모음|컬렉션|라이브러리|스택)", description):
        return "collection"
    return kind


def parse_rows():
    seen = Counter()
    for path in sorted((ROOT / "categories").glob("*.md")):
        category = path.stem
        section = ""
        fields = []
        for line_number, row in enumerate(path.read_text().splitlines(), 1):
            if row.startswith("## "):
                section = row.split()[-1]
                fields = []
            if not row.startswith("|") or re.fullmatch(r"\|[-: |]+\|\s*", row):
                continue
            cells = [cell.strip() for cell in re.split(r"(?<!\\)\|", row)[1:-1]]
            if cells[0] in {"이름", "레포"}:
                fields = cells
                continue
            if len(fields) != len(cells):
                raise ValueError(f"{path}:{line_number}: row does not match its header")
            data = dict(zip(fields, cells))
            name = data.get("이름") or LINK.sub(r"\1", data["레포"])
            links = list(dict.fromkeys(match[2] for match in LINK.finditer(row)))
            kind = artifact_kind(category, section, name, data.get("설명", ""))
            key = json.dumps([category, section, name, links], ensure_ascii=False)
            digest = hashlib.sha256(key.encode()).hexdigest()[:16]
            seen[digest] += 1
            item_id = f"{category}-{digest}" + (f"-{seen[digest]}" if seen[digest] > 1 else "")
            yield {
                "id": item_id, "category": category, "type": kind,
                "sectionKind": KINDS.get(section), "name": name,
                "row": f"categories/{path.name}#L{line_number}",
                "registeredUrls": links,
                "claimedTools": [x.strip() for x in data.get("도구", "").split("/") if x.strip()],
                "claimedLanguage": LANGUAGE.get(data.get("언어"), data.get("언어") or None),
            }


def build():
    paths = sorted((ROOT / "categories").glob("*.md"))
    rows = list(parse_rows())
    awk = ROOT / ".github/scripts/catalog-rows.awk"
    output = subprocess.check_output(
        ["awk", "-f", awk, *paths], text=True
    )
    if len(rows) != len(output.splitlines()) or len({row["id"] for row in rows}) != len(rows):
        raise ValueError("Catalog snapshot does not cover each parsed row exactly once")

    cases = json.loads((OUT / "cases.json").read_text())
    evidence = json.loads((OUT / "results.json").read_text())
    answers = {record["case"]: record for record in evidence["records"]}
    case_ids = {case["case"] for case in cases}
    if len(case_ids) != len(cases) or len(answers) != len(evidence["records"]) or set(answers) != case_ids:
        raise ValueError("Results must cover each declared practice case exactly once")
    for key, record in answers.items():
        if record["status"] not in {"useful", "limited", "failed"}:
            raise ValueError(f"Unexpected practice outcome for {key}")
        for mode, digest in record.get("answerDigests", {}).items():
            if mode not in {"baseline", "guided"} or hashlib.sha256(record[mode].encode()).hexdigest() != digest:
                raise ValueError(f"Stored answer differs from its recorded digest: {key}/{mode}")
    for case in cases:
        row_ids = case.get("rowIds", [case["rowId"]]) if "rowId" in case else None
        matches = [
            row for row in rows if (
                row["id"] in row_ids if row_ids else
                row["name"] == case["item"] and any(
                    url.startswith("https://github.com/" + case["repo"]) for url in row["registeredUrls"])
            )
        ]
        if len(matches) != (len(row_ids) if row_ids else 1) or any("evidence" in row for row in matches):
            raise ValueError(f"Invalid catalog coverage for case {case['case']}")
        for row in matches:
            row["evidence"] = case["case"]
            row["status"] = answers[case["case"]]["status"]
            row["executionKind"] = answers[case["case"]].get("executionKind", "text_agent")

    row_by_id = {row["id"]: row for row in rows}
    retired_file = OUT / "retired.json"
    if retired_file.is_file():
        retired = json.loads(retired_file.read_text())
        retired_ids = {item["id"] for item in retired}
        if len(retired_ids) != len(retired) or retired_ids & row_by_id.keys():
            raise ValueError("Retired records must have unique IDs outside the active catalog")
    for blocked in evidence.get("blocked", []):
        row = row_by_id.get(blocked["rowId"])
        if row is None or "status" in row or not blocked.get("reason"):
            raise ValueError(f"Expected one unevaluated row for blocker {blocked['item']}")
        row["status"] = "blocked"
        row["blocker"] = blocked["reason"]
    for row in rows:
        row.setdefault("status", "queued")

    def order(row):
        category = row["category"]
        next_rank = NEXT.index(row["name"]) if row["name"] in NEXT else len(NEXT)
        family_rank = PRIORITY.index(category) if category in PRIORITY else len(PRIORITY)
        return (next_rank, family_rank, category, row["id"])

    queue = [row["id"] for row in sorted(rows, key=order) if row["status"] == "queued"]
    output = {
        "schemaVersion": 1,
        "catalogSha256": hashlib.sha256(b"".join(
            path.name.encode() + b"\0" + path.read_bytes() + b"\0" for path in paths
        )).hexdigest(),
        "counts": dict(sorted(Counter(row["status"] for row in rows).items())),
    }
    # Keep generated records diffable: one complete row per line.
    header = json.dumps(output, ensure_ascii=False, indent=2).rstrip()[:-2]
    row_lines = ",\n".join("    " + json.dumps(row, ensure_ascii=False) for row in rows)
    queue_lines = ",\n".join("    " + json.dumps(item) for item in queue)
    return f'{header},\n  "rows": [\n{row_lines}\n  ],\n  "queue": [\n{queue_lines}\n  ]\n}}\n'


def verify_source_coverage(snapshot):
    inventory = json.loads(snapshot)["rows"]
    sources = json.loads((OUT / "sources.json").read_text())
    entries = sources["rows"]
    if sources["rowCount"] != len(inventory) or [e["id"] for e in entries] != [r["id"] for r in inventory]:
        raise SystemExit("Source preflight does not cover the active catalog in inventory order")
    for row, source in zip(inventory, entries):
        if row["status"] == "queued":
            continue
        expected = "blocked_artifact" if row["status"] == "blocked" else "evaluated_artifact"
        if source.get("resolution") != expected:
            raise SystemExit(f"Source resolution differs for {row['id']}; rebuild the source preflight")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    destination = OUT / "inventory.json"
    snapshot = build()
    if args.check:
        if destination.read_text() != snapshot:
            raise SystemExit("Catalog snapshot drifted; run python3 audit/inventory.py and review the diff")
        verify_source_coverage(snapshot)
    else:
        destination.write_text(snapshot)
