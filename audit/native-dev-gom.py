#!/usr/bin/env python3
"""Replay three reviewed hooks in ephemeral offline Node."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
from uuid import uuid4

HERE = Path(__file__).resolve().parent
IMAGES = {
    "node": "docker.io/library/node@sha256:9b3daf9d7e9859e656fbee474011092d9235b866b0f845f6da7134b799d05518",
    "git": "mcr.microsoft.com/playwright@sha256:57fae5814f69e51732ca6f6c664ba86629761d276d2c2b7b6bc2bbba2c453f0c",
}
REVISION = "eed6aa291ad984d436b800e7e1cb8991ef3ff866"
MANIFEST_SHA256 = "2024c68374bf14cb6708032dd55a978620fb4bd6460a4f2939a34884e8e06780"


def source_archive(root):
    manifest_bytes = (HERE / "fixtures/dev-gom-manifest.json").read_bytes()
    if hashlib.sha256(manifest_bytes).hexdigest() != MANIFEST_SHA256:
        raise ValueError("Reviewed artifact manifest differs")
    files = []
    for name, digest in json.loads(manifest_bytes).items():
        source = (root / name).resolve()
        if not source.is_relative_to(root.resolve()):
            raise ValueError(f"Path outside source cache: {name}")
        raw = source.read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f"Artifact digest differs: {name}")
        files.append((name, raw))
    driver = (HERE / "fixtures/dev-gom-cases.cjs").read_bytes()
    files.append(("fixture.cjs", driver))
    archive = io.BytesIO()
    with tarfile.open(fileobj=archive, mode="w") as tar:
        for name, raw in files:
            info = tarfile.TarInfo(name)
            info.size = len(raw)
            tar.addfile(info, io.BytesIO(raw))
    return archive.getvalue(), hashlib.sha256(driver).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Reviewed exact source paths from the fixture manifest")
    parser.add_argument("--suite", choices=IMAGES, default="node")
    args = parser.parse_args()
    payload, fixture_digest = source_archive(args.source)
    image = IMAGES[args.suite]
    docker = ["docker", "--context", "desktop-linux"]
    name = "catalog-dev-gom-" + uuid4().hex[:12]
    command = [
        *docker, "run", "--rm", "--name", name, "--pull", "never", "-i",
        "--network", "none", "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges=true",
        "--user", "65534:65534", "--pids-limit", "64", "--memory", "256m", "--cpus", "0.75",
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=32m,mode=1777", "-e", "HOME=/tmp",
        "-e", "GIT_CONFIG_NOSYSTEM=1", image, "sh", "-eu", "-c",
        'mkdir /tmp/practice; cd /tmp/practice; tar -xf -; node fixture.cjs "$1"', "catalog", args.suite,
    ]
    try:
        run = subprocess.run(command, input=payload, capture_output=True, timeout=30)
    except subprocess.TimeoutExpired:
        subprocess.run([*docker, "stop", "--time", "0", name], timeout=10, capture_output=True)
        raise
    if not run.stdout:
        raise RuntimeError(f"Offline run exited {run.returncode}: {run.stderr.decode(errors='replace')[-500:]}")
    output = json.loads(run.stdout)
    output.update(containerImage=image, revision=REVISION, manifestSha256=MANIFEST_SHA256,
                  fixtureSha256=fixture_digest, exitCode=run.returncode)
    print(json.dumps(output, ensure_ascii=False, indent=2))
    raise SystemExit(run.returncode)


if __name__ == "__main__":
    main()
