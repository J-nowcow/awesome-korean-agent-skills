#!/usr/bin/env python3
"""Stage a pinned MCP release's production dependencies without lifecycle scripts."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
from urllib.parse import urlsplit
from uuid import uuid4

IMAGE = "docker.io/library/node@sha256:9b3daf9d7e9859e656fbee474011092d9235b866b0f845f6da7134b799d05518"
PACKAGE_SHA = "4d40aad87ca180300d1b8153f7a8291ba6520b25819c7a426180f39eb90734fb"
LOCK_SHA = "5d4d8577e53eef9a1f15244ef29bf95e798671598201bcadb20e75148159c4db"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("lock", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    package, lock = args.package.read_bytes(), args.lock.read_bytes()
    if hashlib.sha256(package).hexdigest() != PACKAGE_SHA or hashlib.sha256(lock).hexdigest() != LOCK_SHA:
        raise ValueError("Manifest and lockfile must match the pinned, reviewed inputs")
    project = json.loads(lock)
    if project["packages"][""]["dependencies"] != json.loads(package)["dependencies"]:
        raise ValueError("Manifest dependencies differ from the lockfile")
    for key, dependency in project["packages"].items():
        if key:
            remote = urlsplit(dependency["resolved"])
            if (remote.scheme, remote.netloc) != ("https", "registry.npmjs.org") or not dependency["integrity"].startswith("sha512-"):
                raise ValueError(f"Unexpected lockfile source for {key}")
    payload = io.BytesIO()
    with tarfile.open(fileobj=payload, mode="w") as archive:
        for name, data in {"package.json": package, "package-lock.json": lock}.items():
            item = tarfile.TarInfo(name)
            item.size = len(data)
            archive.addfile(item, io.BytesIO(data))
    docker = ["docker", "--context", "desktop-linux"]
    container = "catalog-mcp-stage-" + uuid4().hex[:16]
    command = [
        *docker, "run", "--rm", "--name", container, "--pull", "never", "-i",
        "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges=true",
        "--user", "65534:65534", "--pids-limit", "128", "--memory", "768m", "--cpus", "1",
        "--tmpfs", "/tmp:rw,nosuid,noexec,size=384m,mode=1777", "-e", "HOME=/tmp",
        IMAGE, "sh", "-eu", "-c",
        "mkdir -p /tmp/stage; cd /tmp/stage; tar xf -; "
        "npm ci --ignore-scripts --omit=dev --no-audit --no-fund --no-bin-links "
        "--registry=https://registry.npmjs.org --fetch-retries=1 --fetch-timeout=15000 >&2; "
        "tar -cf - node_modules",
    ]
    with args.destination.open("xb") as output:
        try:
            subprocess.run(command, input=payload.getvalue(), stdout=output, timeout=130, check=True)
        except subprocess.TimeoutExpired:
            subprocess.run([*docker, "stop", "--time", "0", container], timeout=10, capture_output=True)
            raise


if __name__ == "__main__":
    main()
