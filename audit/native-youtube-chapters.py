#!/usr/bin/env python3
"""Check chapter boundary validity with the pinned SRT parsing tools, offline."""
import argparse
import json
from pathlib import Path

from offline_python import run_fixture

ARTIFACTS = {
    "yt-chapters/chapters.py": "f21f17a74f0b2b6719bbf45b16bf404acb4fa639fc765df46b2aec442ab2dcbe",
    "yt-edit/deadair.py": "61d13cd77e7c31e5e12b6e9e016c7d1ffb92d4a5ec5597dd69b98545c81eb9c3",
}
DRIVER = r"""import json
import os
from pathlib import Path
import subprocess
import sys

status = Path('/proc/self/status').read_text()
isolated = (os.getuid() == 65534 and len(Path('/proc/net/route').read_text().splitlines()) == 1
            and 'CapEff:\t0000000000000000' in status and 'NoNewPrivs:\t1' in status
            and not Path('/var/run/docker.sock').exists()
            and set(os.environ) <= {'HOME', 'LC_CTYPE'})
assert isolated

def timestamp(seconds):
    return f'00:{seconds // 60:02d}:{seconds % 60:02d},000'

def write_srt(name, cues):
    content = []
    for index, (start, end, line) in enumerate(cues, 1):
        content.append(f'{index}\n{timestamp(start)} --> {timestamp(end)}\n{line}\n')
    Path(name).write_text('\n'.join(content))

valid_cues = [
    (0,5,'Welcome and setup'), (5,9,'Tools for the setup'), (9,16,'Arrange the table'),
    (30,37,'Inspect the report'), (37,46,'Review the report'), (46,55,'Confirm the draft'),
    (80,87,'Delivery checklist'), (87,94,'Review the checklist'), (94,100,'Confirm the destination'),
]
write_srt('long.srt', valid_cues)
write_srt('short.srt', [(i * 2, i * 2 + 2, 'Sample line') for i in range(8)])

def chapters(name):
    result = subprocess.run([sys.executable, '-I', 'yt-chapters/chapters.py', name, '--target', '3', '--json'],
                            capture_output=True, text=True, timeout=5)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)

short = chapters('short.srt')
long = chapters('long.srt')
checks = {'longChaptersValid': long['valid'], 'matchesBoundaries': [c['label'] for c in long['chapters']] == ['0:00','0:30','1:20'],
          'minimumDuration': all(c['seconds'] >= 10 for c in long['chapters']), 'rejectsTooShort': not short['valid']}
print(json.dumps({'isolated': isolated, 'python': sys.version, 'checks': checks,
                  'baseline': valid_cues, 'long': long, 'short': short, 'pass': all(checks.values())},
                 ensure_ascii=False))
sys.exit(not all(checks.values()))
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("chapters", type=Path)
    parser.add_argument("deadair", type=Path)
    args = parser.parse_args()
    sources = (args.chapters, args.deadair)
    artifacts = {name: (path, digest) for (name, digest), path in zip(ARTIFACTS.items(), sources)}
    outcome = run_fixture("youtube-chapters", artifacts, DRIVER)
    print(json.dumps(outcome, ensure_ascii=False, indent=2))
    raise SystemExit(outcome["exitCode"])


if __name__ == "__main__":
    main()
