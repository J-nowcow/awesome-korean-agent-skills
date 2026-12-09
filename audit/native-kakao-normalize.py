#!/usr/bin/env python3
"""Verify the pinned Kakao export normalizer with an invented local chat file."""
import argparse
import json
from pathlib import Path

from offline_python import run_fixture

NORMALIZER_SHA = "5a55372846819ac801c302429074424978faeac7efb791e7b2e4bcd641d173b8"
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
export = (
    '--------------- 2026년 6월 9일 화요일 ---------------\n'
    '[가상나래] [오후 2:01] 샘플 완료\n'
    '접힌 부분까지 확인\n'
    '[방봇] [오후 2:02] 가상 안내\n'
    '--------------- 2026년 6월 10일 수요일 ---------------\n'
    '[가상솔비] [오전 12:30] 다음 날 확인\n'
)
Path('practice.txt').write_text(export, encoding='utf-8')

def invoke(since=None):
    command = [sys.executable, '-I', 'normalize.py', '--raw', 'practice.txt', '--out', 'practice.json']
    if since:
        command.extend(['--since', since])
    process = subprocess.run(command, capture_output=True, text=True, timeout=5)
    return {'exit': process.returncode, 'output': Path('practice.json').read_text(encoding='utf-8'),
            'stdout': process.stdout.strip(), 'stderr': process.stderr.strip()}

normal = invoke()
incremental = invoke('2026-06-09 14:01:00')
result = json.loads(normal['output'])
updated = json.loads(incremental['output'])
messages = [
    {'time': '2026-06-09 14:01:00', 'user': '가상나래', 'msg': '샘플 완료\n접힌 부분까지 확인'},
    {'time': '2026-06-10 00:30:00', 'user': '가상솔비', 'msg': '다음 날 확인'},
]
checks = {
    'textNamesAndLocalTimestamps': normal['exit'] == 0 and result['messages'] == messages,
    'systemAnnouncementRemoved': result['filtered_bot_announcement'] == 1 and result['count'] == 2,
    'sinceBoundaryExclusive': incremental['exit'] == 0 and updated['messages'] == messages[1:],
    'originalUnchanged': Path('practice.txt').read_text(encoding='utf-8') == export,
}
print(json.dumps({'isolated': isolated, 'python': sys.version, 'checks': checks, 'pass': all(checks.values()),
                  'modes': {'baseline': {'output': export}, 'guided': normal, 'since': incremental}}, ensure_ascii=False))
sys.exit(not all(checks.values()))
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("normalizer", type=Path)
    args = parser.parse_args()
    outcome = run_fixture("kakao-normalize", {"normalize.py": (args.normalizer, NORMALIZER_SHA)}, DRIVER)
    print(json.dumps(outcome, ensure_ascii=False, indent=2))
    raise SystemExit(outcome["exitCode"])


if __name__ == "__main__":
    main()
