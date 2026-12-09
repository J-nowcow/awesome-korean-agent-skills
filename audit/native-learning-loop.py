#!/usr/bin/env python3
"""Replay the tutorial loop with deterministic messages and a shell-free tool substitute."""
import argparse
import json
from pathlib import Path

from offline_python import run_fixture

SOURCE_SHA = "8feaf7f73da6f9a7f0f030a66ed017bdf13d9884c4537b0b5805a55b43dbfc00"
DRIVER = r"""import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

status = Path('/proc/self/status').read_text()
isolated = (os.getuid() == 65534 and len(Path('/proc/net/route').read_text().splitlines()) == 1
            and 'CapEff:\t0000000000000000' in status and 'NoNewPrivs:\t1' in status
            and not Path('/var/run/docker.sock').exists() and set(os.environ) <= {'HOME', 'LC_CTYPE'})
assert isolated

turns = [
    [SimpleNamespace(type='text', text='Looking at the sample.'),
     SimpleNamespace(type='tool_use', id='fixture-call', input={'command': 'fixture-read'})],
    [SimpleNamespace(type='text', text='The synthetic value is 7.')],
]
submitted = []

def request(**params):
    submitted.append(len(params['messages']))
    return SimpleNamespace(content=turns[len(submitted) - 1])

anthropic = ModuleType('anthropic')
anthropic.Anthropic = lambda **params: SimpleNamespace(messages=SimpleNamespace(create=request))
sys.modules['anthropic'] = anthropic
dotenv = ModuleType('dotenv')
dotenv.load_dotenv = lambda **kwargs: None
sys.modules['dotenv'] = dotenv
os.environ['MODEL_ID'] = 'synthetic-fixture'
spec = importlib.util.spec_from_file_location('tutorial_loop', 'tutorial_loop.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
calls = []

def only_fixture(command):
    assert command == 'fixture-read'
    calls.append(command)
    return '7'

module.run_bash = only_fixture
history = [{'role': 'user', 'content': 'Read the synthetic value.'}]
with contextlib.redirect_stdout(io.StringIO()):
    module.agent_loop(history)
checks = {
    'oneMockToolCall': calls == ['fixture-read'],
    'oneContinuationAfterMixedTurn': submitted == [1, 3] and len(history) == 4,
    'resultBoundToToolId': history[2]['content'] == [{'type': 'tool_result', 'tool_use_id': 'fixture-call', 'content': '7'}],
    'finalTextTurnStops': history[-1]['content'][0].text == 'The synthetic value is 7.',
}
events = ['assistant: progress + tool_use', 'user: tool_result fixture-call = 7', history[-1]['content'][0].text]
print(json.dumps({'isolated': isolated, 'python': sys.version, 'checks': checks, 'pass': all(checks.values()),
                  'modes': {'baseline': {'output': 'Looking at the sample.'}, 'guided': {'output': '\n'.join(events)}},
                  'transport': 'Synthetic model API responses. The exact loop ran. The shell adapter was replaced.'}))
sys.exit(not all(checks.values()))
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path)
    args = parser.parse_args()
    outcome = run_fixture("teaching-loop", {"tutorial_loop.py": (args.artifact, SOURCE_SHA)}, DRIVER)
    print(json.dumps(outcome, indent=2))
    raise SystemExit(outcome["exitCode"])


if __name__ == "__main__":
    main()
