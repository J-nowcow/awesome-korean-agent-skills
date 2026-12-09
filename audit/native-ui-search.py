#!/usr/bin/env python3
"""Replay the reviewed focus query against exact UX and Tailwind reference data."""
import argparse
import json
from pathlib import Path

from offline_python import run_fixture

ARTIFACTS = {
    "scripts/core.py": "4da8d3c084fc03326ed9eb5e29b5e83e7ef01666527b320596f5c857f7c479df",
    "data/ux-guidelines.csv": "03b89ae5e237ab2f23a2e9a7ecebd5d70e42776341d0d7eb7302393fbd79c26a",
    "data/stacks/html-tailwind.csv": "d05a581d20af57b8ca0104a6d31d90a07c437d500662a96c3029fc2f9a4678ee",
}
DRIVER = r"""import importlib.util
import json
import os
from pathlib import Path
import sys

status = Path('/proc/self/status').read_text()
isolated = (os.getuid() == 65534 and len(Path('/proc/net/route').read_text().splitlines()) == 1
            and 'CapEff:\t0000000000000000' in status and 'NoNewPrivs:\t1' in status
            and not Path('/var/run/docker.sock').exists() and set(os.environ) <= {'HOME', 'LC_CTYPE'})
assert isolated

spec = importlib.util.spec_from_file_location('catalog_ui_core', 'scripts/core.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
ux_query = 'focus not obscured'
stack_query = 'focus scroll margin sticky header'
baseline_ux = module.search('sticky header obscures focused form input keyboard scroll offset', domain='ux')
baseline_stack = module.search_stack('scroll-margin-top focus-visible invalid input sticky banner', 'html-tailwind')
guidance = module.search(ux_query, domain='ux')
stack = module.search_stack(stack_query, 'html-tailwind')
ux_rows = guidance['results']
stack_rows = stack['results']

def contains(rows, pattern):
    return any(pattern.lower() in ' '.join(str(value) for value in row.values()).lower() for row in rows)

checks = {
    'findsMinimumAndEnhanced': contains(ux_rows, 'focus not obscured (minimum)')
                               and contains(ux_rows, 'focus not obscured (enhanced)'),
    'suggestsStickyOffset': contains(ux_rows, 'scroll-padding'),
    'stackProvidesPracticalOffset': contains(stack_rows, 'scroll-margin') or contains(stack_rows, 'scroll-mt'),
    'baselineFoundSpecificObscuredRule': contains(baseline_ux['results'], 'focus not obscured'),
}
passed = all(checks[key] for key in ('findsMinimumAndEnhanced', 'suggestsStickyOffset', 'stackProvidesPracticalOffset'))
print(json.dumps({'isolated': isolated, 'python': sys.version, 'checks': checks,
                  'pass': passed, 'modes': {
                      'baseline': {'output': json.dumps({'ux': baseline_ux, 'stack': baseline_stack}, indent=2)},
                      'guided': {'output': json.dumps({'ux': guidance, 'stack': stack}, indent=2)},
                  }}))
sys.exit(not passed)
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("core", type=Path)
    parser.add_argument("ux_csv", type=Path)
    parser.add_argument("tailwind_csv", type=Path)
    args = parser.parse_args()
    outcome = run_fixture("ui-search", {
        path: (file, ARTIFACTS[path]) for path, file in zip(ARTIFACTS, (args.core, args.ux_csv, args.tailwind_csv))
    }, DRIVER)
    print(json.dumps(outcome, indent=2))
    raise SystemExit(outcome["exitCode"])


if __name__ == "__main__":
    main()
