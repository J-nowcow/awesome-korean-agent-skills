#!/usr/bin/env python3
"""Replay the pinned tracker's snapshot diff and README render without a network client."""
import argparse
import json
from pathlib import Path

from offline_python import run_fixture

TRACKER_SHA = "536afa26c21622041bf8cebb0005bb8c3b243984cd42941c4951e2bab43bde92"
DRIVER = r"""import importlib.util
import json
import os
from pathlib import Path
import sys
from types import ModuleType

status = Path('/proc/self/status').read_text()
isolated = (os.getuid() == 65534 and len(Path('/proc/net/route').read_text().splitlines()) == 1
            and 'CapEff:\t0000000000000000' in status and 'NoNewPrivs:\t1' in status
            and not Path('/var/run/docker.sock').exists() and set(os.environ) <= {'HOME', 'LC_CTYPE'})
assert isolated

def reject_fetch(*args, **kwargs):
    raise AssertionError('This fixture has no HTTP fetch stage')

stub = ModuleType('httpx')
stub.get = reject_fetch
sys.modules['httpx'] = stub
spec = importlib.util.spec_from_file_location('tracker', 'tracker.py')
tracker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tracker)
old = [{'id':'A'}, {'id':'B'}]
new = [{'id':'B', 'name':'B', 'url':'https://example.invalid/B', 'description':'one | two'},
       {'id':'C', 'name':'C', 'url':'https://example.invalid/C'}]
readme = '# Synthetic\n\n' + tracker.TABLE_START + '\nstale table\n' + tracker.TABLE_END + '\n\nKeep this paragraph.\n'
Path('README.md').write_text(readme)
added, removed = tracker.diff_counts(old, new)
tracker.rewrite_readme(new)
updated = Path('README.md').read_text()
checks = {
    'counts': (added, removed) == (1, 1),
    'stableSnapshot': tracker.diff_counts(new, new) == (0, 0),
    'newRowsOnly': '[B]' in updated and '[C]' in updated and 'stale table' not in updated,
    'pipeEscaped': 'one \\| two' in updated,
    'outsideSectionPreserved': updated.startswith('# Synthetic\n\n') and updated.endswith('\n\nKeep this paragraph.\n'),
}
print(json.dumps({'isolated': isolated, 'python': sys.version, 'checks': checks, 'pass': all(checks.values()),
                  'transport': 'Fail-closed stand-in for httpx.get; only diff and render were called.',
                  'modes': {'baseline': {'output': readme}, 'guided': {'output': updated, 'added': added, 'removed': removed}}}))
sys.exit(not all(checks.values()))
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tracker", type=Path)
    args = parser.parse_args()
    outcome = run_fixture("tracker", {"tracker.py": (args.tracker, TRACKER_SHA)}, DRIVER)
    print(json.dumps(outcome, indent=2))
    raise SystemExit(outcome["exitCode"])


if __name__ == "__main__":
    main()
