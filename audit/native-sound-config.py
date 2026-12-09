#!/usr/bin/env python3
"""Replay one isolated event toggle in the pinned notification hook."""
import argparse
import json
from pathlib import Path

from offline_python import run_fixture

UPDATE_SHA = "468f813a03d6a4e4288bfb3ce3ae3af9adcfa4424cd947ac1ae1033253cc0bec"
DUPLICATE_SHA = "c582a0fadbae75167da3b1233d594fe53213497c920db3cec7d03f01afda375a"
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

config = Path('.plugin-config/hook-sound-notifications.json')
config.parent.mkdir()
hooks = Path('plugin/hooks/hooks.json')
hooks.parent.mkdir()
starting_hooks = {'hooks': {
    'PostToolUse': [{'description': 'sound for tool', 'enabled': True},
                    {'description': 'record tool result', 'enabled': True}],
    'SessionStart': [{'description': 'sound on startup', 'enabled': True}],
}}
sound_config = {'enabled': True, 'volume': 0.5,
                'hooks': {'PostToolUse': {'enabled': False}, 'SessionStart': {'enabled': True}}}

def replay(settings):
    original = json.dumps(settings)
    config.write_text(original)
    hooks.write_text(json.dumps(starting_hooks))
    lock = Path('plugin/.state/.update-hooks-config.lock')
    lock.unlink(missing_ok=True)
    run = subprocess.run(['/usr/bin/node', 'plugin/scripts/update-hooks-config.js'],
                         capture_output=True, text=True, check=True, timeout=3)
    assert lock.exists(), 'Hook script did not reach native duplicate guard'
    return {'hooks': json.loads(hooks.read_text())['hooks'], 'configUnchanged': config.read_text() == original,
            'exitCode': run.returncode}

top_level = replay(sound_config)
nested = replay({'soundNotifications': sound_config})
checks = {
    'topLevelNoChange': top_level['hooks'] == starting_hooks['hooks'],
    'nestedTogglesOnlyTarget': (not nested['hooks']['PostToolUse'][0]['enabled']
                                and nested['hooks']['PostToolUse'][1:] == starting_hooks['hooks']['PostToolUse'][1:]
                                and nested['hooks']['SessionStart'] == starting_hooks['hooks']['SessionStart']),
    'configIncludingVolumeUntouched': nested['configUnchanged'],
}
node = subprocess.check_output(['/usr/bin/node', '--version'], text=True).strip()
print(json.dumps({'isolated': isolated, 'node': node, 'checks': checks, 'pass': all(checks.values()),
                  'modes': {'topLevel': top_level, 'documentedNested': nested}}))
sys.exit(not all(checks.values()))
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("update_js", type=Path)
    parser.add_argument("duplicate_js", type=Path)
    args = parser.parse_args()
    outcome = run_fixture("sound-config", {
        "plugin/scripts/update-hooks-config.js": (args.update_js, UPDATE_SHA),
        "plugin/scripts/utils/duplicate-prevention.js": (args.duplicate_js, DUPLICATE_SHA),
    }, DRIVER, with_git=True)
    print(json.dumps(outcome, indent=2))
    raise SystemExit(outcome["exitCode"])


if __name__ == "__main__":
    main()
