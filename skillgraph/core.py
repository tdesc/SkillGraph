"""Namespaced access to the portable Engineering Core."""

from pathlib import Path
from shutil import copyfile

from .compiler import compile_skill, load_spec, load_yaml, read
from .engineering import CHECKS

ROOT = Path(__file__).with_name("core_skills")


def names():
    return ["core/" + name for name in sorted(CHECKS)]


def locate(name):
    if name not in names():
        raise ValueError(f"unknown bundled check {name}")
    return ROOT / name.split("/")[1]


def compile_core(name):
    return compile_skill(locate(name), operation=name)


def catalog():
    rows = []
    for name in names():
        _, front, _ = read(locate(name) / "SKILL.md").split("---", 2)
        rows.append(dict(name=name, description=load_yaml(front)["description"]))
    return rows


def describe(name):
    folder = locate(name)
    schema, _ = CHECKS[folder.name]
    return dict(
        name=name,
        schema=schema.model_json_schema(),
        example=load_yaml(read(folder / "cases.yaml"))[0]["input"],
        instructions=read(folder / "SKILL.md"),
    )


def test(name, folder=None):
    folder = folder or locate(name)
    cases = load_yaml(read(folder / "cases.yaml"))
    if not cases:
        raise ValueError(f"no examples for {name}")
    graph = compile_skill(folder, operation=name)
    results = []
    for case in cases:
        out = graph.invoke({"input": case["input"]})
        facts = out["facts"]
        evidence = facts["evidence"][0]
        passed = (
            out["status"] == "ok"
            and facts["result"] == case["expected"]
            and evidence.get("via") == name
            and all(
                k in evidence and evidence[k] == v
                for k, v in case.get("evidence", {}).items()
            )
        )
        results.append(dict(id=case["id"], passed=passed, actual=facts["result"]))
    return dict(name=name, passed=all(r["passed"] for r in results), cases=results)


def install(selected, dest):
    """Export instructions and examples. Refuse existing skill names before copying."""
    root = Path(dest).expanduser()
    folders = [locate(n) for n in selected]
    if len(set(folders)) != len(folders):
        raise ValueError("duplicate skill")
    for folder in folders:
        load_spec(folder)
        target = root / folder.name
        if target.exists() or target.is_symlink():
            raise ValueError(f"refusing to overwrite {target}")
    root.mkdir(parents=True, exist_ok=True)
    for folder in folders:
        target = root / folder.name
        target.mkdir()
        for filename in ("SKILL.md", "skill.graph.yaml", "cases.yaml"):
            copyfile(folder / filename, target / filename)
    return dict(installed=[str(root / f.name) for f in folders])
