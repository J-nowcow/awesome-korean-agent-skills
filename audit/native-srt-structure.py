#!/usr/bin/env python3
"""Exercise the pinned SRT parser on a small original cue and a reversed interval."""
import argparse
import json
from pathlib import Path

from offline_python import run_fixture

PARSER_SHA = "f39cfc992bf6379beef4f75e8962c1eedecc46d80a5f3ff5d265c18715f1afb5"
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
fixture = '4\n00:00:03,250 --> 00:00:04,700\nPaper folds.\n'
Path('original.srt').write_text(fixture)
Path('reversed.srt').write_text('4\n00:00:04,700 --> 00:00:03,250\nPaper folds.\n')

def run(name, *flags):
    call = subprocess.run([sys.executable, '-I', 'parse_srt.py', name, *flags],
                          text=True, capture_output=True, timeout=4)
    return {'exit': call.returncode, 'output': call.stdout.strip(), 'stderr': call.stderr.strip()}

normal = run('original.srt', '--stats')
plain = run('original.srt', '--text-only')
reversed_timing = run('reversed.srt')
result = json.loads(normal['output'])
checks = {
    'exactFields': normal['exit'] == 0 and result['subtitles'] == [{
        'index': 4, 'start_time': '00:00:03,250', 'end_time': '00:00:04,700',
        'start_ms': 3250, 'end_ms': 4700, 'duration_ms': 1450, 'text': 'Paper folds.',
    }],
    'exactDuration': result['statistics']['total_duration_ms'] == 1450,
    'plainText': plain['exit'] == 0 and plain['output'] == 'Paper folds.',
}
acceptsReversedTiming = reversed_timing['exit'] == 0 and json.loads(reversed_timing['output'])['subtitles'][0]['duration_ms'] == -1450
print(json.dumps({'isolated': isolated, 'python': sys.version, 'checks': checks, 'pass': all(checks.values()),
                  'acceptsReversedTiming': acceptsReversedTiming,
                  'modes': {'baseline': {'output': fixture}, 'guided': normal, 'reversed': reversed_timing, 'plain': plain}}))
sys.exit(not all(checks.values()))
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parser", type=Path)
    args = parser.parse_args()
    outcome = run_fixture("srt-structure", {"parse_srt.py": (args.parser, PARSER_SHA)}, DRIVER)
    print(json.dumps(outcome, indent=2))
    raise SystemExit(outcome["exitCode"])


if __name__ == "__main__":
    main()
