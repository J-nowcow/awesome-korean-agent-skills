#!/usr/bin/env python3
"""Exercise the pinned offline patent-search planner without querying any source."""
import argparse
import json
from pathlib import Path

from offline_python import run_fixture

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
    outcome = run_fixture("patent", {"scope_plan.py": (args.scope_source, SOURCE_SHA256)}, DRIVER)
    outcome["sourceSha256"] = SOURCE_SHA256
    print(json.dumps(outcome, ensure_ascii=False, indent=2))
    raise SystemExit(outcome["exitCode"])


if __name__ == "__main__":
    main()
