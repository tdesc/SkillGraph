import json
from pathlib import Path

import pytest
import yaml

from skillgraph import Operator, compile_skill, load_spec
from skillgraph.cli import BUILTINS, main
from skillgraph.compiler import load_yaml, source_hash
from skillgraph.draft import init


def fixtures():
    for path in sorted(p for p in BUILTINS.iterdir() if p.is_dir()):
        for c in load_yaml((path / "cases.yaml").read_text()):
            yield pytest.param(path, c, id=f"{path.name}-{c['id']}")


@pytest.mark.parametrize("path,case", list(fixtures()))
def test_case(path, case):
    graph = compile_skill(path)
    out = graph.invoke({"input": case["input"]})
    assert out["status"] == "ok"
    assert out["facts"]["result"] == case["expected"]
    assert [s["op"] for s in out["trace"]] == case["trace"]
    assert all("result" not in s["facts"] for s in out["trace"])


@pytest.fixture
def skill(tmp_path):
    folder = BUILTINS / "operator-critic"
    for filename in ["skill.graph.yaml", "SKILL.md", "cases.yaml"]:
        (tmp_path / filename).write_bytes((folder / filename).read_bytes())
    return tmp_path


def write(p, spec):
    (p / "skill.graph.yaml").write_text(yaml.safe_dump(spec))


@pytest.mark.parametrize(
    "raw",
    [
        "a: 1\na: 2",
        "x: &a 42\ny: *a",
        "x: !!str 3",
        "1: true",
        "a: .inf",
        "[" * 25 + "]" * 25,
        "a" * 65537,
        "a: !!python/object/apply:os.system ['bad']",
    ],
)
def test_strict_yaml(raw):
    with pytest.raises((ValueError, yaml.YAMLError)):
        load_yaml(raw)


@pytest.mark.parametrize(
    "change",
    [
        lambda s: s.update(allow_revision=False),
        lambda s: s.update(version=2),
        lambda s: s.update(version=True),
        lambda s: s.update(entry="missing"),
        lambda s: s.update(max_steps=0),
        lambda s: s.update(max_steps=65),
        lambda s: s["nodes"]["review"].update(op="shell"),
        lambda s: s["nodes"]["review"].update(extra=1),
        lambda s: s["nodes"]["review"]["routes"].pop("block"),
        lambda s: s["nodes"]["review"]["routes"].update(other="report"),
        lambda s: s["nodes"]["review"]["routes"].update(block="missing"),
        lambda s: s["nodes"]["propose"].pop("on_exhausted"),
        lambda s: s["nodes"].update(orphan={"op": "report", "routes": {"done": "END"}}),
        lambda s: s["nodes"]["report"]["routes"].update(done="review"),
    ],
)
def test_bad_graph(skill, change):
    spec = load_spec(skill)
    change(spec)
    write(skill, spec)
    with pytest.raises(ValueError):
        compile_skill(skill)


def test_drift(skill):
    (skill / "SKILL.md").write_text("never repeat")
    with pytest.raises(ValueError, match="changed"):
        compile_skill(skill)


def test_yaml_controls_real_retry(skill):
    case = load_yaml((skill / "cases.yaml").read_text())[2]
    graph = compile_skill(skill)
    assert graph.invoke({"input": case["input"]})["facts"]["result"] == "accepted"
    spec = load_spec(skill)
    spec["nodes"]["propose"]["max_visits"] = 1
    write(skill, spec)
    assert (
        compile_skill(skill).invoke({"input": case["input"]})["facts"]["result"]
        == "held"
    )
    assert main(["test", str(skill)]) == 1


def test_global_breaker(skill):
    spec = load_spec(skill)
    spec["max_steps"] = 30
    spec["nodes"]["propose"]["on_exhausted"] = "propose"
    write(skill, spec)
    case = load_yaml((skill / "cases.yaml").read_text())[3]
    out = compile_skill(skill).invoke({"input": case["input"]})
    assert (out["steps"], out["status"]) == (30, "limit")


def test_forbid_preseeded_facts(skill):
    out = compile_skill(skill).invoke(
        {"input": {"candidates": []}, "facts": {"result": "accepted"}, "steps": 100}
    )
    assert out["facts"]["result"] == "held"
    assert out["steps"] == 2


def test_draft(tmp_path):
    raw = load_spec(BUILTINS / "ast-scanner")
    del raw["source_sha256"]
    md = "# Test\n\n```skillgraph\n" + yaml.safe_dump(raw) + "```\n"
    (tmp_path / "SKILL.md").write_text(md)
    result = init(tmp_path)
    with pytest.raises(FileExistsError):
        init(tmp_path)
    with pytest.raises(FileNotFoundError):
        compile_skill(tmp_path)
    Path(result["draft"]).rename(tmp_path / "skill.graph.yaml")
    assert load_spec(tmp_path)["source_sha256"] == source_hash(md)


def test_prose(tmp_path, monkeypatch):
    (tmp_path / "SKILL.md").write_text("Call report")
    with pytest.raises(ValueError):
        init(tmp_path)
    monkeypatch.setattr(
        "skillgraph.draft.generate",
        lambda *a: (
            '{"entry":"finish","max_steps":1,"nodes":{"finish":{"op":"report","routes":{"done":"END"}}}}'
        ),
    )
    assert init(tmp_path, "local", "fake")["draft"].endswith("draft.yaml")


def test_registry(tmp_path):
    (tmp_path / "SKILL.md").write_text("test")
    write(
        tmp_path,
        dict(
            version=1,
            entry="hello",
            nodes={"hello": {"op": "custom", "routes": {"ok": "END"}}},
            max_steps=1,
            source_sha256=source_hash("test"),
        ),
    )
    with pytest.raises(ValueError):
        compile_skill(tmp_path)
    reg = {"custom": Operator(("ok",), lambda x, f: ("ok", {"result": x["msg"]}))}
    assert (
        compile_skill(tmp_path, reg).invoke({"input": {"msg": "hey"}})["facts"][
            "result"
        ]
        == "hey"
    )


@pytest.mark.parametrize("cmd", ["test", "compile", "explain"])
def test_cli(cmd, capsys):
    assert main([cmd, "ast-scanner"]) == 0
    assert json.loads(capsys.readouterr().out)


def test_cli_failure():
    assert main(["run", "ast-scanner", "--input", "[]"]) == 2


def test_permission_is_not_a_substring():
    x = {
        "allowed": "read_only",
        "required": [],
        "candidates": [{"action": "read", "evidence": []}],
    }
    with pytest.raises(ValueError, match="lists"):
        compile_skill(BUILTINS / "operator-critic").invoke({"input": x})


def test_typed_values():
    graph = compile_skill(BUILTINS / "hypothesis-driven-closed-loop")
    out = graph.invoke({"input": {"requested": True, "delivered": 1, "applied": 1}})
    assert out["facts"]["result"] == "adapter"


def test_draft_rejects_unmentioned_operation(tmp_path, monkeypatch):
    (tmp_path / "SKILL.md").write_text(
        "---\nname: review\n---\nCall parse, scan and report."
    )
    spec = load_spec(BUILTINS / "operator-critic")
    del spec["source_sha256"]
    monkeypatch.setattr("skillgraph.draft.generate", lambda *a: json.dumps(spec))
    with pytest.raises(ValueError, match="unknown operation"):
        init(tmp_path, "local", "fake")
    assert not (tmp_path / "skill.graph.draft.yaml").exists()


def test_explicit_vocabulary(tmp_path, monkeypatch):
    (tmp_path / "SKILL.md").write_text("Inspect Python definitions.")
    spec = load_spec(BUILTINS / "ast-scanner")
    del spec["source_sha256"]
    monkeypatch.setattr("skillgraph.draft.generate", lambda *a: json.dumps(spec))
    with pytest.raises(ValueError, match="--ops"):
        init(tmp_path, "local", "fake")
    assert init(tmp_path, "local", "fake", ["parse", "scan", "report"])["draft"]
