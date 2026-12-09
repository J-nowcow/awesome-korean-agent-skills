#!/usr/bin/env python3
"""Validate synthetic file-mode handoff pairs using the exact public checker."""
import argparse
import json
from pathlib import Path

from offline_python import run_fixture

SOURCE_SHA = "d256c0f89a17281fcc50a47f320fefdfcc1675e174472cf51c9029046a557bfb"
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

md = '''
# HANDOFF — 가상 문서 점검
- 이슈: 없음 — 이 파일이 원본
- 작성: 2026-12-10 05:00:00.000
- 작업 이슈/PR: 없음
- 브랜치: `docs-sample`
- HEAD: `abc1234`

## 지금 어디까지
가상 문서 초안 완료
## 검증 결과 (원문)
```
안 돌림
```
## 실행 중인 것
없음
## 미결 판단
링크 검사 대기
## 다음에 칠 명령
```
cd /tmp/practice
python3 check-links.py
```
## 함정
검사는 아직 돌리지 않았다.
'''.lstrip()
yaml = '''
schema_version: "1"
meta:
  written_at: "2026-12-10 05:00:00.000"
  branch: "docs-sample"
  head: "abc1234"
state:
  status: "draft"
last_verification:
  - result: "안 돌림"
next_steps:
  - do: "링크 검사"
    check: "python3 check-links.py"
'''.lstrip()

def replay(markdown, structured):
    Path('HANDOFF.md').write_text(markdown)
    Path('HANDOFF.yaml').write_text(structured)
    commands = (['HANDOFF.md', '--as-file'], ['HANDOFF.yaml', '--yaml', '--pair', 'HANDOFF.md'])
    runs = [subprocess.run([sys.executable, '-I', 'check_handoff.py', *flags],
                           timeout=3, capture_output=True, text=True) for flags in commands]
    return {'codes': [r.returncode for r in runs], 'output': '\n'.join((r.stdout+r.stderr).strip() for r in runs)}

good = replay(md, yaml)
short = replay(md.replace('abc1234', 'abc123'), yaml.replace('abc1234', 'abc123'))
mismatched = replay(md, yaml.replace('abc1234', 'deadbee'))
checks = {
    'validPairAccepted': good['codes'] == [0, 0],
    'sixCharactersRejectedInMarkdown': short['codes'][0] == 1 and '7~40' in short['output'],
    'mismatchedRevisionRejected': mismatched['codes'][1] == 1 and 'deadbee' in mismatched['output'],
}
print(json.dumps({'isolated': isolated, 'python': sys.version, 'checks': checks, 'pass': all(checks.values()),
                  'modes': {'baseline': mismatched, 'guided': good, 'sixCharacterHead': short}}, ensure_ascii=False))
sys.exit(not all(checks.values()))
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checker", type=Path)
    args = parser.parse_args()
    outcome = run_fixture("handoff-check", {"check_handoff.py": (args.checker, SOURCE_SHA)}, DRIVER)
    print(json.dumps(outcome, ensure_ascii=False, indent=2))
    raise SystemExit(outcome["exitCode"])


if __name__ == "__main__":
    main()
