#!/usr/bin/env python3
"""Compare a matched and mismatched storyboard number in the pinned linter."""
import argparse
import json
from pathlib import Path

from offline_python import run_fixture

SOURCE_SHA256 = "fadf90d645d45d9584f635a6bb908eddbfa55d5422d615f09efecddae3003d73"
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
header = [
    '画风：线条画', '色板：paper', '角色：无',
    '| 时间段 | 画面里的物 | 它在做什么 | 镜头 | 屏上字 | 做法 |',
    '|---|---|---|---|---|---|',
]
good = [
    '| 0–3 | 木盒 | 滑进桌面 | 横移 | | 素材 |',
    '| 3–7 | 橡皮擦 | 落入木盒 | 缓推 | 8块 | 素材 |',
    '| 7–12 | 木盒 | 翻开盖子 | 拉远 | | 素材 |',
]

def lint(filename, rows):
    Path(filename).write_text('\n'.join(header + rows) + '\n')
    result = subprocess.run([sys.executable, '-I', 'storyboard_lint.py', filename, '--script', 'voice.txt'],
                            capture_output=True, text=True, timeout=6)
    return {'exit': result.returncode, 'output': result.stdout.strip(), 'stderr': result.stderr.strip()}

Path('voice.txt').write_text('最后木盒里有8块橡皮擦。')
bad_rows = [good[0], good[1].replace('8块','9块'), good[2]]
bad = lint('number-mismatch.md', bad_rows)
fixed = lint('number-matched.md', good)
checks = {'detectsMismatch': bad['exit'] == 1 and '⑨数字' in bad['output'],
          'passesAfterCorrection': fixed['exit'] == 0 and '⑨数字' not in fixed['output']}
print(json.dumps({'isolated': isolated, 'python': sys.version, 'checks': checks,
                  'baseline': bad, 'guided': fixed, 'pass': all(checks.values())}, ensure_ascii=False))
sys.exit(not all(checks.values()))
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    outcome = run_fixture("storyboard", {"storyboard_lint.py": (args.source, SOURCE_SHA256)}, DRIVER)
    print(json.dumps(outcome, ensure_ascii=False, indent=2))
    raise SystemExit(outcome["exitCode"])


if __name__ == "__main__":
    main()
