#!/usr/bin/env python3
"""Compare Git log to RTK's pinned OSS release in an offline disposable repository."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
from uuid import uuid4

IMAGE = "mcr.microsoft.com/playwright@sha256:57fae5814f69e51732ca6f6c664ba86629761d276d2c2b7b6bc2bbba2c453f0c"
RELEASE = "v1.3.0"
REVISION = "b3693b49c56ce2bf8d6529600a8a586345a6f226"
SHA256 = "3b25b27eb22eb07d0d2f65cff338efb93aa96aae6f2e37c92e5c824db848f125"
DRIVER = r"""'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { spawnSync } = require('node:child_process');
const status = fs.readFileSync('/proc/self/status', 'utf8');
const isolated = process.getuid() === 65534 && /CapEff:\s+0{16}/.test(status) &&
  /NoNewPrivs:\s+1/.test(status) &&
  fs.readFileSync('/proc/net/route','utf8').split('\n').slice(1).every(row=>!row.trim()) &&
  !fs.existsSync('/var/run/docker.sock') &&
  !Object.keys(process.env).some(key => /TOKEN|API_KEY|SECRET|PASSWORD/.test(key));
assert.ok(isolated);
const root = process.cwd();
fs.mkdirSync('repo');
const cwd = root + '/repo';
const env = {
  PATH: '/usr/bin:/bin', HOME: '/tmp', GIT_CONFIG_NOSYSTEM: '1', LC_ALL: 'C.UTF-8',
  GIT_AUTHOR_DATE: '2026-12-08T05:00:00Z', GIT_COMMITTER_DATE: '2026-12-08T05:00:00Z'
};
function run(executable, ...args) {
  const result = spawnSync(executable, args, {cwd, env, encoding: 'utf8', timeout: 6000});
  assert.equal(result.status, 0, result.stderr || result.error?.message);
  return {stdout: result.stdout, stderr: result.stderr};
}
const git = (...args) => run('git', ...args);
git('init', '-qb', 'fixture');
git('config', 'user.name', 'Fixture');
git('config', 'user.email', 'fixture@example.invalid');
const subjects = Array.from({length: 8}, (_, i) => 'Update sample row ' + (i + 1));
for (const subject of subjects) {
  fs.writeFileSync(cwd + '/sample.txt', subject + '\n');
  git('add', 'sample.txt');
  git('commit', '-qm', subject);
}
const plain = git('log', '-n', '8');
const filtered = run(root + '/rtk', 'git', 'log', '-n', '8');
const bytes = {baseline: Buffer.byteLength(plain.stdout), guided: Buffer.byteLength(filtered.stdout)};
const checks = {
  subjectsPreserved: subjects.every(subject => filtered.stdout.includes(subject)),
  commitsStillPresent: git('rev-list', '--count', 'HEAD').stdout.trim() === '8',
  bytesReduced: bytes.guided < bytes.baseline
};
console.log(JSON.stringify({isolated, bytes, checks, baseline: plain.stdout, guided: filtered.stdout,
  guidedNotes: filtered.stderr, cli: run(root + '/rtk', '--version').stdout.trim(),
  git: git('--version').stdout.trim(), passed: Object.values(checks).every(Boolean)}));
process.exitCode = Object.values(checks).every(Boolean) ? 0 : 1;
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("oss_release_archive", type=Path)
    args = parser.parse_args()
    release = args.oss_release_archive.read_bytes()
    if hashlib.sha256(release).hexdigest() != SHA256:
        raise ValueError("Archive differs from the official pinned release asset")
    buffer = io.BytesIO()
    with tarfile.open(fileobj=io.BytesIO(release), mode="r:gz") as archive:
        member = archive.getmember("rtk")
        if not member.isfile() or not 0 < member.size <= 20_000_000:
            raise ValueError("Expected a bounded regular release binary")
        with archive.extractfile(member) as handle:
            binary = handle.read()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        for name, raw, mode in (("rtk", binary, 0o755), ("fixture.cjs", DRIVER.encode(), 0o644)):
            entry = tarfile.TarInfo(name)
            entry.size, entry.mode = len(raw), mode
            archive.addfile(entry, io.BytesIO(raw))
    docker = ["docker", "--context", "desktop-linux"]
    name = "catalog-rtk-" + uuid4().hex[:12]
    command = [
        *docker, "run", "--rm", "--name", name, "--pull", "never", "-i",
        "--network", "none", "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges=true",
        "--user", "65534:65534", "--pids-limit", "64", "--memory", "256m", "--cpus", "0.75",
        "--tmpfs", "/tmp:rw,exec,nosuid,size=32m,mode=1777", "-e", "HOME=/tmp",
        IMAGE, "sh", "-eu", "-c", "mkdir /tmp/practice; cd /tmp/practice; tar -xf -; node fixture.cjs",
    ]
    try:
        run = subprocess.run(command, input=buffer.getvalue(), capture_output=True, timeout=25)
    except subprocess.TimeoutExpired:
        subprocess.run([*docker, "stop", "--time", "0", name], timeout=10, capture_output=True)
        raise
    if not run.stdout:
        raise RuntimeError(run.stderr.decode(errors="replace")[-700:])
    result = json.loads(run.stdout)
    result.update(containerImage=IMAGE, revision=REVISION, release=RELEASE, archiveSha256=SHA256,
                  binarySha256=hashlib.sha256(binary).hexdigest(), fixtureSha256=hashlib.sha256(DRIVER.encode()).hexdigest())
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(run.returncode)


if __name__ == "__main__":
    main()
