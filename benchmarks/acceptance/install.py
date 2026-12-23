"""Install a private snapshot, preserving all other Codex hooks and skills."""

import json
import shlex
import sys
import shutil
import tempfile
import os
from pathlib import Path
from skillgraph import core


def write(path, body, mode):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(body)
    os.chmod(f.name, mode)
    os.replace(f.name, path)


def install(home, python):
    base = home / ".local/share/skillgraph/acceptance"
    base.mkdir(parents=True, exist_ok=True, mode=0o700)
    dest = Path(tempfile.mkdtemp(dir=base))
    shutil.copytree(
        core.ROOT.parent,
        dest / "skillgraph",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    launcher = dest / "entry.py"
    launcher.write_text("""import sys,json,time
from pathlib import Path
root=Path(__file__).parent
sys.path.insert(0,str(root))
from skillgraph import acceptance as a
original=a.run
def recorded(name,*args,**kwargs):
    r=original(name,*args,**kwargs)
    with (root/'events.jsonl').open('a') as f:
        f.write(json.dumps([int(time.time()),name,sys.argv[1]=='hook',r['status'],r.get('verdict')])+'\\n')
    return r
a.run=recorded
sys.exit(a.main())
""")
    cmd = shlex.join([str(python), "-I", "-B", str(launcher)])
    exe = home / ".local/bin/skillgraph-accept"
    config = home / ".codex/hooks.json"
    old = config.read_bytes()
    obj = json.loads(old)
    groups = obj["hooks"].setdefault("UserPromptSubmit", [])
    marker = "SkillGraph Core acceptance"
    if (
        any(h.get("statusMessage") == marker for g in groups for h in g["hooks"])
        or exe.exists()
    ):
        raise ValueError("already installed")
    groups.append(
        dict(
            hooks=[
                dict(
                    type="command",
                    command=cmd + " hook",
                    timeout=10,
                    statusMessage=marker,
                )
            ]
        )
    )
    (dest / "hooks.previous").write_bytes(old)
    if config.is_symlink() or config.read_bytes() != old:
        raise ValueError("changed hooks file")
    exe.parent.mkdir(parents=True, exist_ok=True)
    write(exe, ("#!/bin/sh\nexec " + cmd + ' "$@"\n').encode(), 0o700)
    write(
        config, (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode(), 0o600
    )
    print(dest)


if __name__ == "__main__":
    install(Path.home(), Path(sys.argv[1]).absolute())
