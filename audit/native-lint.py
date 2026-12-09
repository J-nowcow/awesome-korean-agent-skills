#!/usr/bin/env python3
"""Run the statically reviewed bogoseo report linter in an offline Python container."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from uuid import uuid4

IMAGE = "docker.io/library/python@sha256:758d04216452bb905dc25d2c34792b88c111eb4306b754a4cabb655293fca8a5"
LINT_SHA = "0f7ef82c24845a2336b2b29ecae84d630272e356d7e3c21274aff841299836db"
BOOTSTRAP = """import base64,errno,fcntl,json,os,runpy,socket,struct,sys
payload = json.load(sys.stdin)
def denied_write(path):
    try:
        open(path,'w').close()
        return False
    except OSError as exc:
        return exc.errno in {errno.EACCES,errno.EPERM,errno.EROFS}
limits = dict(line.strip().split(':',1) for line in open('/proc/self/status') if ':' in line)
with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as net:
    up = []
    for _, name in socket.if_nameindex():
        request = struct.pack('16sH14x',name.encode(),0)
        flags = struct.unpack('16sH14x',fcntl.ioctl(net.fileno(),0x8913,request))[1]
        if flags & 1:
            up.append(name)
probe = {
    'loopbackOnly': up == ['lo'],
    'readOnlyRoot': denied_write('/root-canary'),
    'ephemeralTmpWritable': os.access('/tmp',os.W_OK),
    'zeroCaps': int(limits['CapEff'].strip(),16) == 0,
    'noNewPrivileges': limits['NoNewPrivs'].strip() == '1',
    'unprivilegedUid': os.getuid() == 65534,
    'noDockerSocket': not os.path.exists('/var/run/docker.sock'),
    'noCredentials': not any(hint in name.upper() for name in os.environ
                             for hint in ['TOKEN','API_KEY','PASSWORD','SECRET']),
}
print(json.dumps(probe),flush=True)
if not all(probe.values()):
    raise SystemExit('Isolation check failed')
open('/tmp/lint.py','wb').write(base64.b64decode(payload['source']))
open('/tmp/report.md','w').write(payload['fixture'])
sys.argv = ['/tmp/lint.py','/tmp/report.md','--json']
runpy.run_path('/tmp/lint.py',run_name='__main__')
"""


def run_lint(source, fixture):
    import base64
    if hashlib.sha256(source).hexdigest() != LINT_SHA:
        raise ValueError("Source differs from the reviewed lint artifact")
    container = f"catalog-lint-{uuid4().hex[:16]}"
    docker = ["docker", "--context", "desktop-linux"]
    args = [
        *docker, "run", "--name", container, "--rm", "--pull", "never", "-i",
        "--network", "none", "--read-only", "--cap-drop", "ALL", "--security-opt",
        "no-new-privileges=true", "--user", "65534:65534", "--pids-limit", "64",
        "--memory", "192m", "--cpus", "0.75", "--tmpfs", "/tmp:rw,noexec,nosuid,size=32m,mode=1777",
        IMAGE, "python3", "-I", "-S", "-c", BOOTSTRAP,
    ]
    payload = json.dumps({"source": base64.b64encode(source).decode("ascii"), "fixture": fixture})
    try:
        result = subprocess.run(args, input=payload, text=True, capture_output=True, timeout=24)
    except subprocess.TimeoutExpired:
        subprocess.run([*docker, "stop", "--time", "0", container], timeout=10, capture_output=True)
        raise
    if result.returncode not in {0, 1}:
        raise RuntimeError(f"Container or linter returned {result.returncode}")
    probe, sep, findings = result.stdout.partition("\n")
    if not sep or not findings.strip():
        raise RuntimeError(f"Missing sandbox probe or lint result: {(result.stdout + result.stderr)[-500:]}")
    return {"environment": IMAGE, "sourceSha256": LINT_SHA, "isolation": json.loads(probe),
            "status": result.returncode, "findings": json.loads(findings)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("fixture", type=Path)
    args = parser.parse_args()
    print(json.dumps(run_lint(args.source.read_bytes(), args.fixture.read_text()), ensure_ascii=False, indent=2))
