from pathlib import Path
import json
import socket
import threading

import pytest

from skillgraph import v4
from skillgraph.cli import main
from skillgraph.compiler import load_yaml

ROOT = Path(__file__).parents[1] / "examples" / "v4"
REQUEST = load_yaml((ROOT / "request.yaml").read_text())
PLAN = load_yaml((ROOT / "plan.yaml").read_text())


def link(step="check", record="x", **options):
    return dict(id=step, skill="why-is-that", record=record, **options)


def plan(*steps, unanswered=False):
    return dict(version=4, steps=list(steps), unanswered=unanswered)


def record(witnessed):
    return dict(chain=["send", "read"], witnessed=witnessed)


def test_route_checks_nested_input_and_does_not_decide_by_shape(monkeypatch):
    def deny(*a, **kw):
        pytest.fail("unexpected execution")

    monkeypatch.setattr(v4, "_graph", deny)
    monkeypatch.setattr(socket.socket, "connect", deny)
    x = record(["send"])
    req = dict(
        question="Who authorized the deployment?",
        records={"x": x, "y": dict(chain=["bad"])},
    )
    pkt = v4.route(req)
    assert pkt["candidates"] == {"x": ["why-is-that"], "y": []}
    assert list(pkt["menu"]) == ["why-is-that"]
    assert v4.route(req, lambda _: plan(unanswered=True))["steps"] == []

    def evade(packet):
        packet["candidates"]["y"].append("why-is-that")
        return plan(link(record="y"))

    with pytest.raises(ValueError, match="ineligible"):
        v4.route(req, evade)


def test_composition_runs_branches_and_propagates_only_their_own_evidence():
    result = v4.compose(PLAN, REQUEST["records"])
    assert result["status"] == "ok"
    assert list(result["results"]) == ["payload", "trail", "provider"]
    assert [r["result"] for r in result["results"].values()] == [
        "preserved",
        "gap",
        "unwired",
    ]
    for row in result["results"].values():
        assert row["evidence"][0]["via"] == "core/" + row["skill"]
    data = REQUEST["records"].copy()
    data["message"] = dict(data["message"], received={})
    result = v4.compose(PLAN, data)
    assert result["results"]["provider"]["status"] == "skipped"
    assert result["results"]["payload"]["result"] == "dropped"
    assert result["status"] == "ok"


def test_parallel_parents_then_join(monkeypatch):
    fence = threading.Barrier(2)
    seen = []
    real = v4._graph("why-is-that")

    class Observed:
        def invoke(self, request):
            key = request["input"]["chain"][0]
            if key != "join":
                fence.wait(timeout=5)
            else:
                assert set(seen) == {"left", "right"}
            seen.append(key)
            return real.invoke(request)

    monkeypatch.setattr(v4, "_graph", lambda _: Observed())
    steps = [
        link("a", "left"),
        link("b", "right"),
        link("child", "join", after=["a", "b"]),
    ]
    d = {k: dict(chain=[k], witnessed=[]) for k in ["left", "right", "join"]}
    assert v4.compose(plan(*steps), d)["status"] == "ok"
    assert seen[-1] == "join"


def test_conflicts_are_scoped_and_unrelated_results_coexist():
    r = {"a": record(["send"]), "b": record(["send", "read"])}
    steps = [link("before", "a"), link("after", "b")]
    assert v4.compose(plan(*steps), r)["status"] == "ok"
    for s in steps:
        s["claim"] = "covered"
    result = v4.compose(plan(*steps), r)
    assert result["status"] == "conflict"
    assert result["conflicts"] == {"covered": {"before": "gap", "after": "documented"}}


def test_missing_input_blocks_only_dependent_steps():
    r = {"x": record([])}
    out = v4.compose(plan(link("a", "y"), link("b", after=["a"]), link("other")), r)
    assert out["status"] == "partial"
    assert [x["status"] for x in out["results"].values()] == [
        "missing_input",
        "blocked",
        "ok",
    ]
    assert v4.compose(plan(link()), {"x": dict(batch=[r])})["status"] == "failed"
    assert v4.compose(plan(link(), unanswered=True), r)["status"] == "partial"
    assert v4.compose(plan(unanswered=True), r)["status"] == "unsupported"


def test_gated_descendants_never_run_if_parent_skipped():
    spec = plan(link("a"), link("b", when={"a": "documented"}), link("c", after=["b"]))
    state = v4.compile_plan(spec).invoke(
        {"records": {"x": record([])}, "results": {"a": {"status": "ok"}}}
    )
    assert state["results"]["a"]["result"] == "gap"
    assert (
        state["results"]["b"]["status"] == state["results"]["c"]["status"] == "skipped"
    )


@pytest.mark.parametrize(
    "bad",
    [
        plan(),
        dict(plan(link()), version=3),
        plan(link(), link()),
        plan(link(after=["gone"])),
        plan(link("a", when={"b": "ok"}), link("b", after=["a"])),
        plan(dict(link(), skill="../bad")),
        plan(dict(link(), skill="absent")),
        plan(link(command="ignored")),
        plan(*[link("x" + str(i)) for i in range(33)]),
    ],
)
def test_bad_plan_fails_closed(bad):
    with pytest.raises(ValueError):
        v4.compile_plan(bad)


def test_cli_route_and_compose(tmp_path, capsys):
    req = str(ROOT / "request.yaml")
    spec = str(ROOT / "plan.yaml")
    assert main(["route", req]) == 0
    assert len(json.loads(capsys.readouterr().out)["candidates"]) == 3
    assert main(["route", req, "--execute"]) == 2
    assert main(["route", req, "--plan", spec, "--execute"]) == 0
    out = json.loads(capsys.readouterr().out)
    records = tmp_path / "records.json"
    records.write_text(json.dumps(REQUEST["records"]))
    assert main(["compose", spec, "--records", str(records)]) == 0
    assert json.loads(capsys.readouterr().out)["results"] == out["results"]
    assert main(["compose", spec, "--mermaid"]) == 0
    assert "run_payload --> run_provider" in capsys.readouterr().out


def test_endpoint_is_optional_and_constrained(monkeypatch, capsys):
    from skillgraph import compose_cli

    calls = []

    def stub(url, model, max_tokens):
        def generate(prompt):
            calls.append(prompt)
            return json.dumps(PLAN)

        return generate

    monkeypatch.setattr(compose_cli, "endpoint_client", stub)
    assert (
        main(
            [
                "route",
                str(ROOT / "request.yaml"),
                "--model",
                "demo",
                "--endpoint",
                "local",
                "--execute",
            ]
        )
        == 0
    )
    assert len(calls) == 1 and "silent-unwired" in calls[0]
    assert json.loads(capsys.readouterr().out)["status"] == "ok"


def test_agent_guide_runs_the_same_example():
    src = ROOT.parents[1] / "skills" / "skill-graph-router" / "SKILL.md"
    example = load_yaml(src.read_text().split("```yaml", 1)[1].split("```", 1)[0])
    assert v4.compose(example, REQUEST["records"]) == v4.compose(
        PLAN, REQUEST["records"]
    )


def test_all_32_steps_fit():
    steps = [link("s0")] + [
        link("s" + str(i), after=["s" + str(i - 1)]) for i in range(1, 32)
    ]
    r = v4.compile_plan(plan(*steps)).invoke(
        {"records": {"x": record(["send", "read"])}}
    )
    assert len(r["results"]) == 32 and r["status"] == "ok"
