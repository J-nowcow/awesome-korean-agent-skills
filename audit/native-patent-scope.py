#!/usr/bin/env python3
"""Exercise the pinned offline patent-search planner without querying any source."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
from uuid import uuid4

IMAGE = "docker.io/library/python@sha256:758d04216452bb905dc25d2c34792b88c111eb4306b754a4cabb655293fca8a5"
SOURCE_SHA256 = "5b6b8496f7bffd6c5b9b52e28f72e30e870f641abb5a7d52da0a71ac443494d2"
DRIVER = """import json
import os
from pathlib import Path
import subprocess
import sys

status = Path('/proc/self/status').read_text()
route = Path('/proc/net/route').read_text().splitlines()
isolated = (len(route) == 1 and os.getuid() == 65534 and
            'CapEff:\\t0000000000000000' in status and 'NoNewPrivs:\\t1' in status and
            not Path('/var/run/docker.sock').exists() and
            not any(any(word in name for word in ('TOKEN', 'SECRET', 'KEY', 'PASSWORD'))
                    for name in os.environ))
assert isolated

def use(*args):
    return subprocess.run([sys.executable, '-I', 'scope_plan.py', *args],
                          capture_output=True, text=True, timeout=5)

quick = use('--preset', 'quick', '--jurisdiction', 'KR', '--out', 'scope.json')
assert quick.returncode == 0, quick.stderr
scope = json.loads(Path('scope.json').read_text())
sources = {item['id']: item for item in scope['sources']}
fto = use('--preset', 'fto', '--jurisdiction', 'KR', '--compact')
assert fto.returncode == 0, fto.stderr
more = json.loads(fto.stdout)
google = next(item for item in more['sources'] if item['id'] == 'google_patents')
overwrite = use('--preset', 'standard', '--out', 'scope.json')
invalid = use('--preset', 'custom', '--jurisdiction', 'KR')
required = {
    'quickPublicationsOnly': scope['kipris_rest_modules'] == ['publications'],
    'quickManualWithoutKey': sources['kipris_publications']['execution_state'] == 'manual',
    'ftoAddsLegalStatus': 'legal_status' in more['kipris_rest_modules'],
    'discoveryRequiresOfficialCheck': google['execution_state'] == 'discovery-only',
    'noAutomaticRequests': all(plan['estimates']['automated_external_requests'] == 0 for plan in (scope, more)),
    'localSafetyFlags': all(not value for plan in (scope, more) for value in plan['safety'].values()),
    'refusesOverwrite': overwrite.returncode == 2 and scope == json.loads(Path('scope.json').read_text()),
    'rejectsEmptyCustom': invalid.returncode == 2,
}
print(json.dumps({'python': sys.version, 'isolation': isolated, 'checks': required,
                  'quick': scope, 'fto': more, 'pass': all(required.values())}, ensure_ascii=False))
sys.exit(not all(required.values()))
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scope_source", type=Path)
    args = parser.parse_args()
    code = args.scope_source.read_bytes()
    if hashlib.sha256(code).hexdigest() != SOURCE_SHA256:
        raise ValueError("Planner differs from the statically reviewed source")
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        for filename, content in (("scope_plan.py", code), ("fixture.py", DRIVER.encode())):
            entry = tarfile.TarInfo(filename)
            entry.size = len(content)
            archive.addfile(entry, io.BytesIO(content))
    docker = ["docker", "--context", "desktop-linux"]
    name = "catalog-patent-" + uuid4().hex[:12]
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
    result.update(containerImage=IMAGE, sourceSha256=SOURCE_SHA256, exitCode=run.returncode)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(run.returncode)


if __name__ == "__main__":
    main()
