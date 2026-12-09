#!/usr/bin/env python3
"""Replay the pinned Minutes_Expert render using a public template and a positive control."""
import argparse
import hashlib
import json
from pathlib import Path
from shutil import copyfile
import subprocess
from tempfile import TemporaryDirectory

from offline_python import IMAGE, run_fixture

SCRIPT_SHA = "48c97bc4cd9803d5ddf8e70c3653bfb3de2568156085c60b4ac9566ef5595584"
TEMPLATE_SHA = "b92f4582fcad9809709d57359d43780ad77aff722f18c96f976a39c4427e86f2"
WHEELS = (
    ("python-docx", "1.2.0", "python_docx-1.2.0-py3-none-any.whl",
     "3fd478f3250fbbbfd3b94fe1e985955737c145627498896a8a6bf81f4baf66c7"),
    ("lxml", "6.0.2", "lxml-6.0.2-cp313-cp313-musllinux_1_2_aarch64.whl",
     "8f8d0cbd0674ee89863a523e6994ac25fd5be9c8486acfc3e5ccea679bad2679"),
    ("typing-extensions", "4.15.0", "typing_extensions-4.15.0-py3-none-any.whl",
     "f0fa19c6845758ab08074a0cfa8b7aecb71c999ca73d62883bc25cc018c4e548"),
)
DRIVER = r"""import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import sys

status = Path('/proc/self/status').read_text()
isolated = (os.getuid() == 65534 and len(Path('/proc/net/route').read_text().splitlines()) == 1
            and 'CapEff:\t0000000000000000' in status and 'NoNewPrivs:\t1' in status
            and not Path('/var/run/docker.sock').exists() and set(os.environ) <= {'HOME', 'LC_CTYPE'})
assert isolated

from docx import Document

spec = importlib.util.spec_from_file_location('minutes_gen', 'generate_docx.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

meeting = {
    'DATE': '2026-06-09 10:00',
    'LOCATION': '가상 화상 회의',
    'ATTENDEES': '가상나래, 가상솔비',
    'AGENDA': '샘플 검토',
    'DISCUSSION': '설문 검토는 논의만 진행. 담당자와 기한은 미정.',
    'DECISIONS': '출력 양식 A 채택',
    'ACTION_ITEMS': '가상나래가 6월 11일까지 샘플 2개 작성',
}
markers = ('샘플 검토', '출력 양식 A 채택', '6월 11일까지 샘플 2개 작성')
positive = Document()
for key in meeting:
    positive.add_paragraph('{{' + key + '}}')
positive.add_table(rows=1, cols=1).cell(0, 0).text = '{{ACTION_ITEMS}}'
positive.save('control.docx')

def paragraphs(file):
    doc = Document(file)
    return [p.text for p in doc.paragraphs] + [
        p.text for table in doc.tables for row in table.rows for cell in row.cells for p in cell.paragraphs
    ]

def render(template, output):
    messages = io.StringIO()
    with contextlib.redirect_stdout(messages):
        module.generate_minutes(template, output, meeting)
    return {'output': '\n'.join(paragraphs(output)), 'stdout': messages.getvalue(),
            'fileWritten': Path(output).is_file()}

baseline = {'output': '\n'.join(paragraphs('minutes_template.docx'))}
supplied = render('minutes_template.docx', 'vendor-template.docx')
control = render('control.docx', 'positive-control.docx')
checks = {
    'suppliedTemplateCreatedFile': supplied['fileWritten'],
    'suppliedTemplateReplacedSample': all(marker in supplied['output'] for marker in markers),
    'suppliedTemplateUnchangedText': supplied['output'] == baseline['output'],
    'positiveControlReplacedParagraphs': all(marker in control['output'] for marker in markers),
    'positiveControlReplacedTableCell': control['output'].count(meeting['ACTION_ITEMS']) == 2,
}
passed = checks['suppliedTemplateReplacedSample'] and checks['positiveControlReplacedTableCell']
print(json.dumps({'isolated': isolated, 'python': sys.version, 'checks': checks, 'pass': passed,
                  'modes': {'baseline': baseline, 'guided': supplied, 'positiveControl': control}}, ensure_ascii=False))
sys.exit(not passed)
"""


def build_runtime(wheels):
    with TemporaryDirectory(prefix="catalog-docx-runtime-") as scratch:
        directory = Path(scratch)
        requirements = []
        for package, version, name, digest in WHEELS:
            original = wheels / name
            if hashlib.sha256(original.read_bytes()).hexdigest() != digest:
                raise ValueError(f"Unexpected public wheel digest for {name}")
            copyfile(original, directory / name)
            requirements.append(f"{package}=={version} --hash=sha256:{digest}")
        (directory / "requirements.txt").write_text("\n".join(requirements) + "\n")
        (directory / "Dockerfile").write_text(
            f"FROM {IMAGE}\nCOPY requirements.txt *.whl /wheels/\n"
            "RUN env -i PATH=/usr/local/bin:/usr/bin:/bin python -m pip --isolated install "
            "--no-index --no-cache-dir --require-hashes --only-binary=:all: --find-links /wheels "
            "-r /wheels/requirements.txt\n"
        )
        image_file = directory / "image-id.txt"
        subprocess.run(
            ["docker", "--context", "desktop-linux", "build", "--network", "none", "--pull=false",
             "--progress", "plain", "--iidfile", str(image_file), scratch],
            check=True, timeout=120, stdout=subprocess.DEVNULL,
        )
        return image_file.read_text().strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("script", type=Path, help="Pinned public generate_docx.py")
    parser.add_argument("template", type=Path, help="Pinned public minutes_template.docx")
    parser.add_argument("wheels", type=Path, help="Directory with the three public hash-pinned ARM64 wheels")
    args = parser.parse_args()
    outcome = run_fixture("minutes-docx", {
        "generate_docx.py": (args.script, SCRIPT_SHA),
        "minutes_template.docx": (args.template, TEMPLATE_SHA),
    }, DRIVER, derived_image=build_runtime(args.wheels))
    outcome.update(baseImage=IMAGE, wheels={name: digest for _, _, name, digest in WHEELS})
    print(json.dumps(outcome, ensure_ascii=False, indent=2))
    raise SystemExit(outcome["exitCode"])


if __name__ == "__main__":
    main()
