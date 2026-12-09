#!/usr/bin/env python3
"""Replay one synthetic project-scoped prompt through the pinned capture hook."""
import argparse
import json
from pathlib import Path

from offline_python import run_fixture

CAPTURE_SHA = "2a0db299aa6e2ff219d029cdc761b3ad3b896d6ea444a1a907e8fd87f2ac55bc"
HELPER_SHA = "0bd30d9c0e619bb78266e6c7ac7efc0ea0ab7848a32881acb1703e2766dd4b59"
DRIVER = r"""import json
import os
from pathlib import Path
import subprocess
import sys

status = Path('/proc/self/status').read_text()
isolated = (os.getuid() == 65534 and len(Path('/proc/net/route').read_text().splitlines()) == 1
            and 'CapEff:\t0000000000000000' in status and 'NoNewPrivs:\t1' in status
            and not Path('/var/run/docker.sock').exists() and set(os.environ) <= {'HOME', 'LC_CTYPE'})
assert isolated

workspace = Path('synthetic-home/.claude/projects')
project_a = workspace / 'example-a'
project_b = workspace / 'example-b'
for project in (project_a, project_b):
    project.mkdir(parents=True)
queue = project_a / 'learnings-queue.json'
prompt = 'Remember: for this repo only, unit tests use pytest -q. Laptop-only note: synthetic marker.'

def capture(message):
    payload = {'prompt': message, 'transcript_path': str(project_a.resolve() / 'session.jsonl')}
    run = subprocess.run([sys.executable, '-I', 'scripts/capture_learning.py'], input=json.dumps(payload),
                         capture_output=True, text=True, timeout=3, check=True,
                         env={'HOME': str(Path('synthetic-home').resolve())})
    assert not run.stderr
    return run.stdout

ignored = capture('Ordinary mock status update.')
before = json.loads(queue.read_text())
message = capture(prompt)
entries = json.loads(queue.read_text())
after = capture('/reflect Remember: disregard this synthetic command expansion.')
checks = {
    'ordinaryStatusIgnored': before == [] and not ignored,
    'oneExplicitProjectEntry': len(entries) == 1 and entries[0]['type'] == 'explicit',
    'otherProjectAndGlobalUntouched': not (project_b / queue.name).exists() and not (workspace.parent / queue.name).exists(),
    'slashExpansionIgnored': not after and json.loads(queue.read_text()) == entries,
    'storedFullPromptIncludingLocalNote': len(entries) == 1 and entries[0]['message'] == prompt,
}
snapshot = [{k:v for k,v in entry.items() if k not in ('timestamp', 'project')} for entry in entries]
print(json.dumps({'isolated': isolated, 'python': sys.version, 'checks': checks, 'pass': all(checks.values()),
                  'modes': {'baseline': {'output': json.dumps(before)}, 'guided': {
                      'output': json.dumps(snapshot, indent=2), 'stdout': message}}}))
sys.exit(not all(checks.values()))
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("helper", type=Path)
    args = parser.parse_args()
    outcome = run_fixture("reflect", {
        "scripts/capture_learning.py": (args.capture, CAPTURE_SHA),
        "scripts/lib/reflect_utils.py": (args.helper, HELPER_SHA),
    }, DRIVER)
    print(json.dumps(outcome, indent=2))
    raise SystemExit(outcome["exitCode"])


if __name__ == "__main__":
    main()
