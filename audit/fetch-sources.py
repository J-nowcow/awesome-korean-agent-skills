#!/usr/bin/env python3
"""Resolve catalog sources for static review. This command never executes downloaded files."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
from urllib.parse import quote, unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = re.compile(r"[\w.-]+", re.ASCII)
TEXT_FILES = {".md", ".mdx", ".txt", ".py", ".sh", ".mjs", ".js", ".json", ".yml", ".yaml"}
CAP = 80_000


def api(endpoint):
    p = subprocess.run(["gh", "api", endpoint], capture_output=True, text=True, timeout=25)
    if p.returncode:
        code = re.search(r"HTTP (\d{3})", p.stderr)
        raise ValueError(f"GitHub request returned HTTP {code[1]}" if code else "GitHub request failed")
    return json.loads(p.stdout)


def registered_location(url):
    parts = urlsplit(url)
    items = list(filter(None, unquote(parts.path).split("/")))
    if parts.scheme != "https" or parts.netloc != "github.com" or len(items) < 2:
        raise ValueError("Registered URL is not a GitHub HTTPS source")
    owner, repo, *rest = items
    repo = repo.removesuffix(".git")
    if not all(COMPONENT.fullmatch(s) and s not in {".", ".."} for s in [owner, repo]):
        raise ValueError("Unexpected GitHub repository identifier")
    return owner + "/" + repo, rest


def review_candidates(row, tree, location):
    candidates = [item for item in tree if item["type"] == "blob"
                  and item.get("size", CAP + 1) <= CAP and PurePosixPath(item["path"]).suffix.lower() in TEXT_FILES]
    name = row["name"].split(" `", 1)[0].casefold()
    target = "/".join(location[2:]) if len(location) >= 3 and location[0] in ("blob", "tree") else ""
    direct = [item for item in candidates if target and item["path"] == target]
    if direct:
        return direct
    if target:
        candidates = [item for item in candidates if item["path"].startswith(target.rstrip("/") + "/")]

    ranked = []
    for item in candidates:
        path = PurePosixPath(item["path"])
        leaf = path.name.casefold()
        exact_name = path.stem.casefold() == name or path.parent.name.casefold() == name
        inside_name = any(part.casefold() == name for part in path.parts)
        if exact_name and path.suffix.lower() in {".md", ".mdx"}:
            score = 0 if leaf == "skill.md" else 1
        elif leaf == "skill.md" and (inside_name or target or len(path.parts) == 1):
            score = 2
        elif leaf in {"readme.md", "readme.ko.md", "readme_ko.md", "readme.txt"}:
            score = 3
        elif inside_name and path.suffix.lower() in {".md", ".mdx"}:
            score = 4
        else:
            continue
        ranked.append((score, len(path.parts), str(path), item))
    return [entry[-1] for entry in sorted(ranked)[:2]]


def resolve(row, root):
    target = root / row["id"]
    record_file = target / "source.json"
    if record_file.exists():
        return json.loads(record_file.read_text())
    target.mkdir(parents=True, exist_ok=True)
    result = {"row": row["id"], "status": "inspect"}
    try:
        repo, location = registered_location(row["registeredUrls"][0])
        details = api("repos/" + repo)
        canonical = details["full_name"]
        ref = location[1] if len(location) >= 3 and location[0] in {"blob", "tree"} else details["default_branch"]
        commit = api(f"repos/{canonical}/commits/{quote(ref, safe='')}")
        revision = commit["sha"]
        tree_sha = commit["commit"]["tree"]["sha"]
        result.update(repo=canonical, revision=revision, registeredRepo=repo,
                      commitDate=commit["commit"]["committer"]["date"], archived=details["archived"],
                      license=(details.get("license") or {}).get("spdx_id"))
        response = api(f"repos/{canonical}/git/trees/{tree_sha}?recursive=1")
        result["treeTruncated"] = response.get("truncated", False)
        paths = review_candidates(row, response["tree"], location)
        result["candidates"] = []
        import base64
        for i, item in enumerate(paths, 1):
            blob = api(f"repos/{canonical}/git/blobs/{item['sha']}")
            raw = base64.b64decode(blob["content"])
            if len(raw) > CAP or b"\x00" in raw:
                continue
            text = raw.decode("utf-8")
            file = f"source-{i}.txt"
            (target / file).write_text(text)
            result["candidates"].append(
                {"path": item["path"], "file": file, "sha256": hashlib.sha256(raw).hexdigest()}
            )
        if not result["candidates"]:
            result.update(status="unresolved", reason="No matching reviewable text artifact in the inspected Git tree")
    except (ValueError, KeyError, IndexError, subprocess.TimeoutExpired, OSError) as error:
        result.update(status="unresolved", reason=str(error))
    record_file.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--item", action="append", default=[])
    parser.add_argument("--offset", type=int, default=0)
    args = parser.parse_args()
    inventory = json.loads((ROOT / "docs/audit/inventory.json").read_text())
    rows = {row["id"]: row for row in inventory["rows"]}
    ids = args.item or inventory["queue"][args.offset:args.offset + args.limit]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for result in pool.map(lambda item_id: resolve(rows[item_id], args.out), ids):
            print(json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
