"""Execute a rehashed Python fixture in the pinned credential-free container."""
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
from shutil import copyfile
import subprocess
import tarfile
from tempfile import TemporaryDirectory
from uuid import uuid4

IMAGE = "docker.io/library/python@sha256:758d04216452bb905dc25d2c34792b88c111eb4306b754a4cabb655293fca8a5"
GIT_IMAGE = "mcr.microsoft.com/playwright@sha256:57fae5814f69e51732ca6f6c664ba86629761d276d2c2b7b6bc2bbba2c453f0c"


def run_fixture(label, artifacts, driver, *, with_git=False, derived_image=None):
    payload = io.BytesIO()
    digests = {}
    with tarfile.open(fileobj=payload, mode="w") as archive:
        for name, (path, digest) in artifacts.items():
            path_in_archive = PurePosixPath(name)
            if (path_in_archive.is_absolute() or path_in_archive.as_posix() != name or
                    not path_in_archive.parts or ".." in path_in_archive.parts or name == "fixture.py"):
                raise ValueError("Expected a canonical relative artifact path")
            raw = path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError(f"Artifact differs from statically reviewed source: {name}")
            entry = tarfile.TarInfo(name)
            entry.size = len(raw)
            archive.addfile(entry, io.BytesIO(raw))
            digests[name] = digest
        driver_bytes = driver.encode()
        entry = tarfile.TarInfo("fixture.py")
        entry.size = len(driver_bytes)
        archive.addfile(entry, io.BytesIO(driver_bytes))
    docker = ["docker", "--context", "desktop-linux"]
    name = f"catalog-{label}-" + uuid4().hex[:12]
    image, python = (GIT_IMAGE, "/usr/bin/python3") if with_git else (IMAGE, "/usr/local/bin/python")
    if derived_image:
        if with_git or not re.fullmatch(r"sha256:[a-f0-9]{64}", derived_image):
            raise ValueError("Expected the local ID of a derived Python image")
        image = derived_image
    cmd = [
        *docker, "run", "--rm", "--name", name, "--pull", "never", "-i",
        "--network", "none", "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges=true",
        "--user", "65534:65534", "--pids-limit", "32", "--memory", "192m", "--cpus", "0.75",
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=16m,mode=1777", "-e", "HOME=/tmp",
        image, "sh", "-eu", "-c",
        f"mkdir /tmp/practice; cd /tmp/practice; tar -xf -; env -i HOME=/tmp {python} -I fixture.py",
    ]
    try:
        run = subprocess.run(cmd, input=payload.getvalue(), capture_output=True, timeout=18)
    except subprocess.TimeoutExpired:
        subprocess.run([*docker, "stop", "--time", "0", name], timeout=10, capture_output=True)
        raise
    if not run.stdout:
        raise RuntimeError(run.stderr.decode(errors="replace")[-500:])
    result = json.loads(run.stdout)
    result.update(containerImage=image, artifacts=digests,
                  fixtureSha256=hashlib.sha256(driver_bytes).hexdigest(), exitCode=run.returncode)
    return result


def build_wheel_runtime(wheels, package_lock, label):
    with TemporaryDirectory(prefix=f"catalog-{label}-runtime-") as scratch:
        directory = Path(scratch)
        requirements = []
        for package, version, name, digest in package_lock:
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
