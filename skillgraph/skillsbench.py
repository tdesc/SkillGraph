"""Two reviewed SkillsBench profiles. Never run submissions on the host."""

import base64
import hashlib
import json
import subprocess

PROFILES = {
    "dialogue-parser": ("8.3.4", "0.3.6", ("dialogue.json", "dialogue.dot")),
    "llm-prefix-cache-replay": ("8.4.1", "0.3.5", ("report.json",)),
}


def manifest(task):
    files = [task / "task.md"]
    for folder in ("environment", "verifier", "oracle"):
        for path in sorted((task / folder).rglob("*")):
            if path.is_symlink():
                raise ValueError("Symlinks not supported")
            if path.is_file():
                files.append(path)
    return {
        str(path.relative_to(task)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in files
    }


def image(task):
    pytest, plugin, _ = PROFILES[task.name]
    context = task / "environment"
    extra = f"\nRUN pip install --no-cache-dir pytest=={pytest} pytest-json-ctrf=={plugin}\n"
    dockerfile = (context / "Dockerfile").read_text() + extra
    result = subprocess.run(
        ["docker", "build", "-q", "-f", "-", str(context.resolve())],
        input=dockerfile,
        text=True,
        capture_output=True,
        timeout=600,
    )
    if result.returncode:
        raise RuntimeError(result.stderr[-2000:])
    return result.stdout.strip().splitlines()[-1]


# Only the fixed output files cross from the no-network agent container.
# No host directory or verifier is mounted during generation or execution.
RUN = """
import base64, json, os, stat, subprocess, sys
from pathlib import Path
Path('solution.py').write_bytes(sys.stdin.buffer.read())
try:
    code = subprocess.run([sys.executable,'solution.py'], timeout=60,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
except subprocess.TimeoutExpired:
    code = 124
files = {}
for name in sys.argv[1:]:
    p = Path(name)
    if p.exists() and stat.S_ISREG(p.lstat().st_mode) and p.stat().st_size <= 4000000:
        files[name] = base64.b64encode(p.read_bytes()).decode()
print(json.dumps(dict(exit=code, files=files)))
"""

CHECK = """
import base64, json, subprocess, sys
from pathlib import Path
for name, data in json.load(sys.stdin).items():
    Path(name).write_bytes(base64.b64decode(data))
subprocess.run(['bash','/verifier/test.sh'], check=True, stdout=sys.stderr, timeout=300)
d = Path('/logs/verifier')
s = json.loads((d/'ctrf.json').read_text())['results']['summary']
print(json.dumps(dict(reward=float((d/'reward.txt').read_text()),
                      passed=s['passed'], tests=s['tests'])))
"""


def container(image_id, script, data, *names, verifier=None, control=None):
    cmd = [
        "docker",
        "run",
        "--rm",
        "-i",
        "--network=none",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--pids-limit=64",
        "--memory=1g",
        "--cpus=1",
        "--ulimit",
        "fsize=16777216:16777216",
        "-e",
        "PIP_NO_INDEX=1",
    ]
    if control:
        for folder, dst in (("oracle", "/oracle"), ("environment/skills", "/skills")):
            cmd.extend(
                [
                    "--mount",
                    f"type=bind,src={(control / folder).resolve()},dst={dst},readonly",
                ]
            )
    if verifier:
        cmd.extend(
            ["--mount", f"type=bind,src={verifier.resolve()},dst=/verifier,readonly"]
        )
    proc = subprocess.run(
        [*cmd, image_id, "python", "-I", "-c", script, *names],
        input=data,
        capture_output=True,
        timeout=330 if verifier else 80,
    )
    if proc.returncode:
        raise RuntimeError(proc.stderr[-2000:].decode(errors="replace"))
    return json.loads(proc.stdout)


def verify(task, out, image_id):
    _, _, names = PROFILES[task.name]
    receipt = json.loads((out / "generation.json").read_text())
    code = (out / "solution.py").read_bytes()
    if (
        receipt["task"] != task.name
        or hashlib.sha256(code).hexdigest() != receipt["code_sha256"]
    ):
        raise ValueError("Task or submission mismatch")
    result = container(image_id, RUN, code, *names)
    return check_outputs(task, image_id, names, receipt, result)


def oracle(task, image_id):
    _, _, names = PROFILES[task.name]
    program = RUN.replace(
        "[sys.executable,'solution.py']", "['bash','/oracle/solve.sh']"
    )
    result = container(image_id, program, b"", *names, control=task)
    return check_outputs(
        task, image_id, names, {"task": task.name, "arm": "oracle"}, result
    )


def check_outputs(task, image_id, names, receipt, result):
    files = result["files"]
    if not set(files).issubset(names):
        raise ValueError("Unexpected output file")
    artifacts = {}
    for name, encoded in files.items():
        data = base64.b64decode(encoded, validate=True)
        if len(data) > 4000000:
            raise ValueError("Oversized output")
        artifacts[name] = hashlib.sha256(data).hexdigest()
    score = container(
        image_id, CHECK, json.dumps(files).encode(), verifier=task / "verifier"
    )
    if not (
        0 <= score["reward"] <= 1
        and score["tests"] > 0
        and 0 <= score["passed"] <= score["tests"]
    ):
        raise ValueError("Invalid verifier receipt")
    return dict(
        **receipt, **score, artifacts=artifacts, exit=result["exit"], image=image_id
    )
