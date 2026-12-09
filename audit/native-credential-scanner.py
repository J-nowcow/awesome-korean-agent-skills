#!/usr/bin/env python3
"""Replay a local staged credential warning with a synthetic, non-secret marker."""
import argparse
import json
from pathlib import Path

from offline_python import run_fixture

SCANNER_SHA = "7de135bc9d61b5c632bff0e9fe6fe65d8051516582f69ae10d4b5d4c23211a86"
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
root = Path.cwd()
repo = root / 'repo'
repo.mkdir()
scanner = root / 'scan_credentials.py'

def git(*args):
    return subprocess.check_output(['git', *args],
                                   cwd=repo, text=True, stderr=subprocess.DEVNULL)

def scan(*args):
    process = subprocess.run([sys.executable, '-I', str(scanner), *args], cwd=repo,
                             text=True, capture_output=True, timeout=4)
    return {'exit': process.returncode, 'output': (process.stdout + process.stderr).strip()}

git('init', '--initial-branch=main')
config = repo / 'config.txt'
config.write_text('title=Synthetic\nmode=example\nport=0\n')
git('add', 'config.txt')
git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-m', 'Base fixture')
clean = scan('--staged')
marker = '-----BEGIN ' + 'PRIVATE KEY-----'
config.write_text(config.read_text() + marker + '\n')
git('add', 'config.txt')
staged = scan('--staged')
whole = scan('config.txt')
checks = {
    'cleanPasses': clean == {'exit': 0, 'output': ''},
    'stagedPatternDetected': staged['exit'] == 1 and 'config.txt:1: pem-private-key' in staged['output'],
    'wholeFileLineRecorded': whole['exit'] == 1 and 'config.txt:4: pem-private-key' in whole['output'],
    'resultRedacted': marker not in staged['output'] and marker not in whole['output'],
}
print(json.dumps({'isolated': isolated, 'python': sys.version, 'git': git('--version').strip(),
                  'checks': checks, 'modes': {'baseline': clean, 'guided': staged, 'wholeFile': whole},
                  'pass': all(checks.values())}))
sys.exit(not all(checks.values()))
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scanner", type=Path)
    args = parser.parse_args()
    outcome = run_fixture("credential", {"scan_credentials.py": (args.scanner, SCANNER_SHA)},
                          DRIVER, with_git=True)
    print(json.dumps(outcome, indent=2))
    raise SystemExit(outcome["exitCode"])


if __name__ == "__main__":
    main()
