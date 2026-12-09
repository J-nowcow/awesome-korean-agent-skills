#!/usr/bin/env python3
"""Replay a public PDF CLI workflow inside a checked macOS sandbox."""
import argparse
import json
import pathlib
import platform
import shutil
import subprocess
import sys
import tempfile


def make_pdf():
    content = b"""BT /F1 11 Tf 48 746 Td (ORDER) Tj 268 0 Td (COUNT) Tj
-268 -22 Td (ALPHA) Tj 268 0 Td (12) Tj
-268 -22 Td (BETA) Tj 268 0 Td (4) Tj ET"""
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 5 0 R /Resources << /Font << /F1 4 0 R >> >> >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
    ]
    data = b"%PDF-1.4\n"
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    at = len(data)
    data += b"xref\n0 6\n0000000000 65535 f \n"
    data += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    return data + f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{at}\n%%EOF\n".encode()


PROBE = """import errno,json,os,socket,sys
def denied(action):
    try:
        action()
        return False
    except OSError as exc:
        return exc.errno in {errno.EPERM, errno.EACCES}
def try_fork():
    child = os.fork()
    if child == 0:
        os._exit(0)
    os.waitpid(child, 0)
out = {
    'outsideReadDenied': denied(lambda: open(sys.argv[1]).read()),
    'outsideWriteDenied': denied(lambda: open(sys.argv[1] + '.write', 'w').close()),
    'networkDenied': denied(lambda: socket.create_connection(('127.0.0.1', int(sys.argv[2])), 1)),
    'forkDenied': denied(try_fork),
    'noInheritedCredentials': set(os.environ) <= {'HOME','TMPDIR','PATH','LANG','__PYVENV_LAUNCHER__'},
}
with open('scratch.txt','w') as sample:
    sample.write('ok')
out['scratchWritable'] = open('scratch.txt').read() == 'ok'
print(json.dumps(out))
"""


def run_native(modes):
    if platform.system() != "Darwin":
        raise ValueError("This native runner requires macOS sandbox-exec")
    python = pathlib.Path(sys.executable).resolve()
    framework = python.parent.parent / "Resources/Python.app/Contents/MacOS/Python"
    pdf = pathlib.Path(shutil.which("pdftotext")).resolve()
    if not isinstance(modes, dict) or set(modes) != {"baseline", "guided"}:
        raise ValueError("Expected baseline and guided modes")
    if not all(mode in {"layout", "plain"} for mode in modes.values()):
        raise ValueError("Only two allowed extraction modes")

    with tempfile.TemporaryDirectory(prefix="catalog-pdf-check-") as directory:
        outside = pathlib.Path(directory).resolve()
        canary = outside / "canary.txt"
        canary.write_text("synthetic outside-sandbox probe")
        scratch = outside / "sandbox"
        scratch.mkdir()
        profile = outside / "trial.sb"
        allow_exec = " ".join(f'(literal "{path}")' for path in [python, framework, pdf])
        read_paths = " ".join(f'(subpath "{path}")' for path in [
            "/System", "/usr/lib", "/Library/Apple", "/opt/homebrew/Cellar", "/opt/homebrew/opt", scratch,
        ])
        profile.write_text(f"""(version 1)
(deny default)
(allow process-exec {allow_exec})
(allow file-read* (literal "/") (literal "/dev/null") (literal "/dev/urandom") {read_paths})
(allow file-read-metadata)
(allow file-write* (subpath "{scratch}") (literal "/dev/null"))
(allow sysctl-read)
(allow mach-lookup (global-name "com.apple.system.logger"))
""")
        sandbox = ["/usr/bin/sandbox-exec", "-f", str(profile)]
        options = dict(cwd=scratch, env={"HOME": str(scratch), "TMPDIR": str(scratch),
                      "PATH": "/usr/bin:/bin", "LANG": "en_US.UTF-8"},
                       text=True, timeout=8, check=True, capture_output=True)
        # A bound local server proves that a policy refusal is not just connection refusal.
        import socket
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            isolation = json.loads(subprocess.run(
                [*sandbox, str(python), "-I", "-S", "-c", PROBE, str(canary), str(listener.getsockname()[1])],
                **options
            ).stdout)
        if not all(isolation.values()):
            raise ValueError("Sandbox probe failed")
        (scratch / "table.pdf").write_bytes(make_pdf())
        version = subprocess.run([*sandbox, str(pdf), "-v"], **options).stderr.splitlines()[0]
        output = {"runtime": version, "isolation": isolation, "modes": {}}
        for key, mode in {**modes, "plainControl": "plain"}.items():
            args = ["-layout"] if mode == "layout" else []
            result = subprocess.run([*sandbox, str(pdf), *args, "table.pdf", "-"], **options).stdout.strip()
            lines = [line for line in result.splitlines() if line.strip()]
            pairs = list(zip(("ORDER", "ALPHA", "BETA"), ("COUNT", "12", "4")))
            correct_rows = len(lines) == len(pairs) and all(
                line.split() == [label, value] for line, (label, value) in zip(lines, pairs)
            )
            columns = [line.index(value) for line, (_, value) in zip(lines, pairs)] if correct_rows else []
            output["modes"][key] = {
                "mode": mode, "output": result,
                "preservedColumns": correct_rows and len(set(columns)) == 1 and columns[0] >= 7,
            }
        return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("modes", type=pathlib.Path)
    args = parser.parse_args()
    print(json.dumps(run_native(json.loads(args.modes.read_text())), indent=2))
