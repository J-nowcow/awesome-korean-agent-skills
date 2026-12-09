#!/usr/bin/env python3
"""Run the pinned paper-search section worker on a generated two-page PDF."""
import argparse
import json
from pathlib import Path

from offline_python import run_fixture

SOURCE = {
    "sections.py": "fec65dad1b8b230b1f7731ce2f11898bd61f6341c76bcca12e597ec68c0adfa1",
    "_section_worker.py": "cede6fc9c49230b1bb2b50efc375d29290027083b6bcdd857b31e1b340eaee99",
    "config.py": "811105cf096e3d928625a8700642d740caacd70bd1e034cd48451b6dab76eee0",
    "__init__.py": "b4aa4c17dab345cb2bdc9c52ab798d9b0258c549300f59645b4a2f9951b9927f",
}
PYPDF_SHA = "662cf29bcb419a36a1365232449624ab40b7c2d0cfc28e54f42eeecd1fd7e844"
DRIVER = r"""import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import sys
from zipfile import ZipFile

status = Path('/proc/self/status').read_text()
isolated = (os.getuid() == 65534 and len(Path('/proc/net/route').read_text().splitlines()) == 1
            and 'CapEff:\t0000000000000000' in status and 'NoNewPrivs:\t1' in status
            and not Path('/var/run/docker.sock').exists() and set(os.environ) <= {'HOME', 'LC_CTYPE'})
assert isolated

with ZipFile('pypdf.whl') as archive:
    for member in archive.infolist():
        path = PurePosixPath(member.filename)
        if path.parts[0] != 'pypdf' or member.is_dir():
            continue
        assert not path.is_absolute() and '..' not in path.parts and path.suffix != '.so'
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(archive.read(member))

sys.path.insert(0, str(Path.cwd()))
import pypdf
from paper_search_mcp.sections import extract_pdf_sections

def pdf_literal(heading, text):
    content = f'BT /F1 11 Tf 48 738 Td ({heading}) Tj 0 -24 Td ({text}) Tj ET'.encode()
    return b'<< /Length ' + str(len(content)).encode() + b' >>\nstream\n' + content + b'\nendstream'

def pdf_page(content_id):
    return f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {content_id} 0 R /Resources << /Font << /F1 5 0 R >> >> >>'.encode()

objects = (
    b'<< /Type /Catalog /Pages 2 0 R >>',
    b'<< /Type /Pages /Kids [3 0 R 4 0 R] /Count 2 >>',
    pdf_page(6), pdf_page(7),
    b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
    pdf_literal('Methods', 'Two synthetic samples.'),
    pdf_literal('Results', 'The output matched twice.'),
)
raw = b'%PDF-1.4\n'
offsets = []
for i, obj in enumerate(objects, 1):
    offsets.append(len(raw))
    raw += f'{i} 0 obj\n'.encode() + obj + b'\nendobj\n'
xref = len(raw)
raw += b'xref\n0 8\n0000000000 65535 f \n'
raw += b''.join(f'{offset:010d} 00000 n \n'.encode() for offset in offsets)
raw += f'trailer\n<< /Size 8 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode()
root = Path('samples')
root.mkdir()
(root / 'paper.pdf').write_bytes(raw)

complete = extract_pdf_sections('paper.pdf', root=root, timeout_seconds=5)
limited = extract_pdf_sections('paper.pdf', max_pages=1, root=root, timeout_seconds=5)
expected = [('methods', 1, 1, 'Two synthetic samples.'), ('results', 2, 2, 'The output matched twice.')]
observed = [(row['label'], row['page_start'], row['page_end'], row['text']) for row in complete['sections']]
checks = {
    'sourcePageSpansAndText': observed == expected,
    'completeResultNotTruncated': not complete['truncated'],
    'onePageLimitIsReported': limited['truncated'] and limited['stop_reasons'] == ['page_limit']
                             and limited['pages_processed'] == 1 and len(limited['sections']) == 1,
    'syntheticSourceUnchanged': (root / 'paper.pdf').read_bytes() == raw,
}
print(json.dumps({'isolated': isolated, 'python': sys.version, 'pypdf': pypdf.__version__,
                  'syntheticPdfSha256': hashlib.sha256(raw).hexdigest(),
                  'checks': checks, 'pass': all(checks.values()),
                  'modes': {'baseline': {'output': 'Page 1: Methods. Page 2: Results. No extracted text.'},
                            'guided': {'output': json.dumps(complete, indent=2), 'pageLimit': limited}}}))
sys.exit(not all(checks.values()))
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("sections", "worker", "config", "init", "pypdf"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    artifacts = {
        "paper_search_mcp/" + path: (file, SOURCE[path])
        for path, file in zip(SOURCE, (args.sections, args.worker, args.config, args.init))
    }
    artifacts["pypdf.whl"] = (args.pypdf, PYPDF_SHA)
    result = run_fixture("paper-sections", artifacts, DRIVER)
    print(json.dumps(result, indent=2))
    raise SystemExit(result["exitCode"])


if __name__ == "__main__":
    main()
