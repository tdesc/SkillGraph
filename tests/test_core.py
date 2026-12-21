"""Portable checks must really run, without an endpoint or an agent runtime."""

import json
import re
import shlex
import socket

import pytest
from jsonschema import Draft202012Validator

from skillgraph import build, compile_skill, load_spec, plan
from skillgraph import core
from skillgraph.cli import main
from skillgraph.compiler import load_yaml

NAMES = """
agent-session-audit audit-architecture-conformance causal-chain-test-audit
circuit-breaker closed-loop-verifier coordinate-agent-tests fable-review
first-causal-break-hunter git-pr-velocity graph-risk-repair human-readable
hypothesis-driven-closed-loop llm-cost-tracker nla-operator-critic nobody-asked
playwright schema-contract-audit silent-unwired skill-router swe-repair-cycle
unnecessary-gate-audit wasted-time why-is-that
""".split()


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def deny(*args, **kwargs):
        pytest.fail("unexpected network connection")

    monkeypatch.setattr(socket.socket, "connect", deny)
    monkeypatch.setattr(socket, "getaddrinfo", deny)


def test_discovery(capsys):
    assert main(["list"]) == 0
    all_names = json.loads(capsys.readouterr().out)
    assert "silent-unwired" in all_names and "core/silent-unwired" in all_names
    assert main(["list", "--core"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert [r["name"] for r in rows] == ["core/" + n for n in sorted(NAMES)]
    assert len({r["description"] for r in rows}) == len(rows)


@pytest.mark.parametrize("slug", NAMES)
def test_portable_graph(slug, tmp_path, capsys):
    name = "core/" + slug
    src = core.locate(name)
    info = core.describe(name)
    md = info["instructions"]
    assert load_yaml(md.split("---", 2)[1])["name"] == slug
    assert not re.search(
        r"/Users/|localhost:|/private/tmp|\.codex/|\bcolony\b", md, re.I
    )
    (tmp_path / "SKILL.md").write_text(md, encoding="utf-8")
    spec = build(tmp_path, version=3)
    assert spec == load_spec(src)
    assert (tmp_path / "skill.graph.yaml").read_bytes() == (
        src / "skill.graph.yaml"
    ).read_bytes()
    assert any(b["kind"] == name for b in spec["ir"]["bindings"])
    schema = Draft202012Validator(info["schema"])
    cases = load_yaml((src / "cases.yaml").read_text())
    assert len({c["id"] for c in cases}) == len(cases) >= 3
    for case in cases:
        schema.validate(case["input"])
    command = re.search(r"^skillgraph run .*", md, re.M)[0]
    assert main(shlex.split(command)[1:]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["facts"]["result"] == cases[0]["expected"]
    assert out["facts"]["coverage"]["external_actions_executed"] is False
    assert out["facts"]["coverage"]["native_bindings"].keys() == {name}
    assert [x["op"] for x in out["trace"]].count("engineering") == 1
    assert "classify" not in [x["op"] for x in out["trace"]]
    report = core.test(name)
    assert report["passed"], report
    graph = compile_skill(tmp_path, operation=name)
    batch = graph.invoke({"input": {"batch": [c["input"] for c in cases]}})
    assert batch["facts"]["result"] == [c["expected"] for c in cases]
    with pytest.raises(ValueError):
        graph.invoke({"input": {}})
    with pytest.raises(ValueError):
        graph.invoke({"input": dict(info["example"], unexpected=True)})


def test_marker_is_bounded_and_host_selected():
    md = "# Review\nCheck the evidence.\n"
    marker = "Local check: core/fable-review"
    assert not plan(md + marker, version=2)["ir"]["bindings"]
    fence = chr(96) * 3
    assert not plan(md + fence + "\n" + marker + "\n" + fence, version=3)["ir"][
        "bindings"
    ]
    for bad in (marker + "-other", marker + "\n" + marker):
        with pytest.raises(ValueError):
            plan(md + bad, version=3)
    path = core.locate("core/fable-review")
    payload = core.describe("core/fable-review")["example"]
    payload["operation"] = "core/fable-review"
    assert compile_skill(path).invoke({"input": payload})["status"] == "model_required"
    with pytest.raises(ValueError):
        compile_skill(path, operation="core/human-readable")


def test_install_and_collision(tmp_path, capsys):
    dest = tmp_path / ".agents" / "skills"
    assert main(["install", "core", "--dest", str(dest)]) == 0
    assert len(list(dest.glob("*/SKILL.md"))) == 23
    assert main(["test", str(dest / "silent-unwired")]) == 0
    local = dest / "silent-unwired" / "SKILL.md"
    local.write_text("custom")
    assert main(["install", "core", "--dest", str(dest)]) == 2
    assert local.read_text() == "custom"
    assert main(["test", str(local.parent)]) == 2
    assert main(["install", "core/../../outside", "--dest", str(dest)]) == 2


def test_preflight_leaves_other_names_untouched(tmp_path):
    (tmp_path / "why-is-that").symlink_to(tmp_path / "absent")
    assert (
        main(
            [
                "install",
                "core/fable-review",
                "core/why-is-that",
                "--dest",
                str(tmp_path),
            ]
        )
        == 2
    )
    assert not (tmp_path / "fable-review").exists()


def test_explicit_name_is_local_and_cannot_be_shadowed(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    name = "core/nobody-asked"
    (tmp_path / name).mkdir(parents=True)
    args = ["run", name, "--input", json.dumps(core.describe(name)["example"])]
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out)["facts"]["result"] == "proposal_only"
    assert main(args + ["--model", "m", "--endpoint", "https://example.invalid"]) == 2
    assert main(["init", name]) == 2
    assert main(["compile", name, "--auto"]) == 2


def test_cost_conflict_and_strict_types():
    graph = core.compile_core("core/llm-cost-tracker")
    row = dict(call="x", input_tokens=27, output_tokens=11, used=True)
    request = dict(calls=[row, row], input_per_million=2, output_per_million=8)
    facts = graph.invoke({"input": request})["facts"]
    assert facts["evidence"][0]["cost_microunits"] == 142
    for bad in [True, -1, "12"]:
        with pytest.raises(ValueError):
            graph.invoke({"input": dict(request, input_per_million=bad)})


def test_temporal_and_identity_controls():
    velocity = core.compile_core("core/git-pr-velocity")
    example = core.describe("core/git-pr-velocity")["example"]
    for time in ("2026-02-02T10:00:00Z", "2026-03-02T10:00:00"):
        with pytest.raises(ValueError):
            velocity.invoke({"input": dict(example, pr_opened=time)})
    graph = core.compile_core("core/agent-session-audit")
    attempts = [
        dict(id=a, parent=b, start=0, end=1, verified=True)
        for a, b in [("a", "b"), ("b", "a")]
    ]
    assert graph.invoke({"input": {"attempts": attempts}})["facts"]["result"] == "cycle"


def test_path_hint_and_explicit_recovery(tmp_path, capsys):
    name = "core/schema-contract-audit"
    path = core.install([name], tmp_path)["installed"][0]
    cli = ["run", path, "--input", json.dumps(core.describe(name)["example"])]
    assert main(cli) == 1
    pending = json.loads(capsys.readouterr().out)
    assert pending["status"] == "model_required"
    assert main(cli + shlex.split(pending["hint"][-len("--operation " + name) :])) == 0
    assert json.loads(capsys.readouterr().out)["facts"]["result"] == "changed"
