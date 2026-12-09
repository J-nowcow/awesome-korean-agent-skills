#!/usr/bin/env python3
"""Exercise the pinned spinner configuration merger on a synthetic profile."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
from uuid import uuid4

IMAGE = "docker.io/library/python@sha256:758d04216452bb905dc25d2c34792b88c111eb4306b754a4cabb655293fca8a5"
ARTIFACTS = {
    "merge-hooks.py": "a370030bac9ae38a0d24cbf46a26b8ae739694988373d7bee29c87a6ed0c066f",
    "snippet.json": "96459a5285e830e7fbb98c7535b42f07c0be27d5229d082a7cf1776cc5197e6d",
}
DRIVER = """import json
import os
from pathlib import Path
import subprocess
import sys

status = Path('/proc/self/status').read_text()
no_route = len(Path('/proc/net/route').read_text().splitlines()) == 1
assert no_route and os.getuid() == 65534
assert 'CapEff:\\t0000000000000000' in status and 'NoNewPrivs:\\t1' in status
assert not Path('/var/run/docker.sock').exists()
assert set(os.environ) <= {'HOME', 'LC_CTYPE'}

user_hook = {'matcher': 'Read', 'hooks': [{'type': 'command', 'command': 'true # user fixture'}]}
original = {'hooks': {'PreToolUse': [user_hook]}, 'spinnerVerbs': {'mode': 'replace', 'verbs': ['Custom']}}
setting = Path('/tmp/synthetic-settings.json')
setting.write_text(json.dumps(original))

def run(*args):
    return subprocess.run([sys.executable, '-I', 'merge-hooks.py', *args, '--settings', str(setting)],
                          capture_output=True, text=True, timeout=6)

first = run('install', '--snippet', 'snippet.json')
assert first.returncode == 0, first.stderr
installed = json.loads(setting.read_text())
second = run('install', '--snippet', 'snippet.json')
assert second.returncode == 0, second.stderr
stable = json.loads(setting.read_text()) == installed
removal = run('remove')
assert removal.returncode == 0, removal.stderr
round_trip = json.loads(setting.read_text())
bad = b'{broken fixture'
setting.write_bytes(bad)
corrupt = run('install', '--snippet', 'snippet.json')
checks = {
    'userHookPreserved': user_hook in installed['hooks']['PreToolUse'],
    'userSpinnerPreserved': original['spinnerVerbs'] == installed['spinnerVerbs'],
    'addsDistinctKoreanLabel': any(h['statusMessage'] == '파일 읽는 중'
                                 for e in installed['hooks']['PreToolUse'] for h in e['hooks']
                                 if 'statusMessage' in h),
    'noDuplicatesOnRetry': stable,
    'restoresUserProfileOnRemoval': round_trip == original,
    'invalidJSONRemainsUnchanged': corrupt.returncode != 0 and setting.read_bytes() == bad,
}
print(json.dumps({'python': sys.version, 'noIPv4Route': no_route, 'checks': checks,
                  'baseline': original, 'installed': installed, 'removed': round_trip,
                  'messages': [first.stdout.strip(), second.stdout.strip(), removal.stdout.strip()],
                  'pass': all(checks.values())}, ensure_ascii=False))
sys.exit(not all(checks.values()))
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("merge_source", type=Path)
    parser.add_argument("snippet", type=Path)
    args = parser.parse_args()
    files = {"merge-hooks.py": args.merge_source.read_bytes(), "snippet.json": args.snippet.read_bytes()}
    for name, raw in files.items():
        if hashlib.sha256(raw).hexdigest() != ARTIFACTS[name]:
            raise ValueError(f"Artifact differs from reviewed source: {name}")
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        for filename, content in (*files.items(), ("fixture.py", DRIVER.encode())):
            entry = tarfile.TarInfo(filename)
            entry.size = len(content)
            archive.addfile(entry, io.BytesIO(content))
    docker = ["docker", "--context", "desktop-linux"]
    name = "catalog-spinner-" + uuid4().hex[:12]
    command = [
        *docker, "run", "--rm", "--name", name, "--pull", "never", "-i",
        "--network", "none", "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges=true",
        "--user", "65534:65534", "--pids-limit", "32", "--memory", "192m", "--cpus", "0.75",
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=16m,mode=1777", "-e", "HOME=/tmp",
        IMAGE, "sh", "-eu", "-c",
        "mkdir /tmp/practice; cd /tmp/practice; tar -xf -; env -i HOME=/tmp /usr/local/bin/python -I fixture.py",
    ]
    try:
        run = subprocess.run(command, input=buffer.getvalue(), capture_output=True, timeout=15)
    except subprocess.TimeoutExpired:
        subprocess.run([*docker, "stop", "--time", "0", name], timeout=10, capture_output=True)
        raise
    if not run.stdout:
        raise RuntimeError(run.stderr.decode(errors="replace")[-500:])
    result = json.loads(run.stdout)
    result.update(containerImage=IMAGE, artifacts=ARTIFACTS, fixtureSha256=hashlib.sha256(DRIVER.encode()).hexdigest(), exitCode=run.returncode)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(run.returncode)


if __name__ == "__main__":
    main()
