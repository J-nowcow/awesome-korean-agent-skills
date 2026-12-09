#!/usr/bin/env python3
"""Test the pinned status-line sample with synthetic usage and local Git metadata."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
from uuid import uuid4

IMAGE = "mcr.microsoft.com/playwright@sha256:57fae5814f69e51732ca6f6c664ba86629761d276d2c2b7b6bc2bbba2c453f0c"
ARTIFACTS = {
    "context-bar.sh": "3b7644b94eaa82c5df46bbf34ffa61d5b2bc4f12976576d966676cfc2c61761f",
    "jq": "6bc62f25981328edd3cfcfe6fe51b073f2d7e7710d7ef7fcdac28d4e384fc3d4",
}
FIXTURE = r"""'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { spawnSync } = require('node:child_process');
const status = fs.readFileSync('/proc/self/status', 'utf8');
const loopbackOnly = fs.readFileSync('/proc/net/route','utf8').split('\n').slice(1).every(row=>!row.trim());
assert.equal(process.getuid(), 65534);
assert.ok(/CapEff:\s+0{16}/.test(status) && /NoNewPrivs:\s+1/.test(status));
assert.ok(loopbackOnly && !fs.existsSync('/var/run/docker.sock'));
assert.ok(Object.keys(process.env).every(k => !/TOKEN|API_KEY|SECRET|PASSWORD/.test(k)));
const env = { PATH: `${process.cwd()}:/usr/bin:/bin`, HOME: '/tmp', LANG: 'C.UTF-8', GIT_CONFIG_NOSYSTEM: '1' };
const run = (command, args, input='') => {
  const attempt = spawnSync(command, args, {env, input, encoding: 'utf8', timeout: 5000});
  assert.equal(attempt.status, 0, attempt.stderr || attempt.error?.message);
  assert.equal(attempt.stderr, '');
  return attempt.stdout.replace(/\x1B\[[0-9;]*m/g,'').trim();
};
const repository = '/tmp/practice/demo';
fs.mkdirSync(repository);
run('git', ['-C', repository, 'init', '-qb', 'fixture']);
fs.writeFileSync(`${repository}/draft.md`, 'Sample status');
const payload = {
  model: {display_name: 'Synthetic model'},
  cwd: repository,
  context_window: {context_window_size: 200000}
};
const transcript = '/tmp/practice/events.jsonl';
fs.writeFileSync(transcript, [
  {type: 'user', message: {content: 'Summarize practice'}},
  {type: 'assistant', message: {usage: {input_tokens: 42000, cache_read_input_tokens: 40000}}},
  {type: 'assistant', isSidechain: true, message: {usage: {input_tokens: 190000}}}
].map(row => JSON.stringify(row)).join('\n') + '\n');
const first = run('bash',['./context-bar.sh'],JSON.stringify(payload));
const second = run('bash',['./context-bar.sh'],JSON.stringify({...payload,transcript_path:transcript}));
const checks = {
  displaysBranchAndChange: second.includes('fixture (draft.md uncommitted, no upstream)'),
  marksMissingTranscriptApproximate: first.includes('~10% of 200k tokens'),
  usesActualMainTranscriptTotal: second.includes('41% of 200k tokens') && !second.includes('95%'),
  showsLastPromptFromSyntheticTranscript: second.includes('Summarize practice')
};
console.log(JSON.stringify({checks, noIPv4Route: loopbackOnly, runtime: process.version,
  jq: run('jq',['--version']), git: run('git',['--version']),
  baseline: JSON.stringify(payload), withoutTranscript: first, withTranscript: second,
  passed: Object.values(checks).every(Boolean)}));
process.exitCode = Object.values(checks).every(Boolean) ? 0 : 1;
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("script", type=Path)
    parser.add_argument("jq_linux_arm64", type=Path)
    args = parser.parse_args()
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        for (name, digest), source in zip(ARTIFACTS.items(), (args.script, args.jq_linux_arm64)):
            data = source.read_bytes()
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"Unexpected reviewed bytes: {name}")
            entry = tarfile.TarInfo(name)
            entry.size = len(data)
            if name == "jq":
                entry.mode = 0o755
            archive.addfile(entry, io.BytesIO(data))
        driver = FIXTURE.encode()
        entry = tarfile.TarInfo("fixture.cjs")
        entry.size = len(driver)
        archive.addfile(entry, io.BytesIO(driver))
    docker = ["docker", "--context", "desktop-linux"]
    name = "catalog-context-bar-" + uuid4().hex[:12]
    command = [
        *docker, "run", "--rm", "--name", name, "--pull", "never", "-i",
        "--network", "none", "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges=true",
        "--user", "65534:65534", "--pids-limit", "64", "--memory", "256m", "--cpus", "0.75",
        "--tmpfs", "/tmp:rw,exec,nosuid,size=32m,mode=1777", "-e", "HOME=/tmp",
        IMAGE, "sh", "-eu", "-c", "mkdir /tmp/practice; cd /tmp/practice; tar -xf -; node fixture.cjs",
    ]
    try:
        run = subprocess.run(command, input=buffer.getvalue(), capture_output=True, timeout=20)
    except subprocess.TimeoutExpired:
        subprocess.run([*docker, "stop", "--time", "0", name], timeout=10, capture_output=True)
        raise
    if not run.stdout:
        raise RuntimeError(run.stderr.decode(errors="replace")[-500:])
    result = json.loads(run.stdout)
    result.update(containerImage=IMAGE, artifacts=ARTIFACTS, fixtureSha256=hashlib.sha256(driver).hexdigest())
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(run.returncode)


if __name__ == "__main__":
    main()
