import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from skillgraph import adaptive as router
from skillgraph import compose_cli
from skillgraph.cli import main
from skillgraph.compiler import load_yaml

ROOT = Path(__file__).parents[1]
EXAMPLE = ROOT / "examples" / "adaptive"
REQUEST = load_yaml((EXAMPLE / "request.yaml").read_text())
SELECT = load_yaml((EXAMPLE / "selection.yaml").read_text())
DIRECT = {**SELECT, "explain": False}
GUIDE = dict(version=4, guides=["why-is-that"], steps=[], unanswered=False)
CALIBRATION = json.loads((ROOT / "benchmarks/v4/results.json").read_text())


def run(plan=DIRECT, req=REQUEST, **kwargs):
    return router.adaptive(req, lambda _: plan, execute=True, **kwargs)


def test_preview_never_calls_answerer_or_executes(monkeypatch):
    fail = Mock(side_effect=AssertionError)
    monkeypatch.setattr(router.v4, "compose", fail)
    out = router.adaptive(REQUEST, lambda _: SELECT, generate=fail)
    assert out["mode"] == "hybrid" and out["status"] == "planned"
    fail.assert_not_called()


def test_text_without_factual_input_or_graph(monkeypatch):
    monkeypatch.setattr(router.v4, "compose", Mock(side_effect=AssertionError))
    req = {"question": "How should we check the evidence trail?"}
    out = run(GUIDE, req)
    assert out["mode"] == "text" and "results" not in out
    assert "witnessed" in out["instructions"]["why-is-that"]
    answer = Mock(return_value="Check the link IDs.")
    assert run(GUIDE, req, generate=answer)["model_text"] == "Check the link IDs."
    assert "witnessed" in answer.call_args.args[0]


def test_direct_decision_and_abstention_do_not_need_prose():
    never = Mock(side_effect=AssertionError)
    out = run(generate=never)
    assert out["mode"] == "graph" and out["results"]["check"]["result"] == "gap"
    out = run(dict(version=4, steps=[], unanswered=True), generate=never)
    assert out["mode"] == "abstain" and out["status"] == "unsupported"
    never.assert_not_called()


def test_hybrid_advice_cannot_write_into_graph_and_sees_only_needed_records():
    model = Mock(return_value='{"status":"ok","result":"documented"}')
    req = {
        **REQUEST,
        "records": {**REQUEST["records"], "irrelevant": {"other": "PRIVATE"}},
    }
    out = run(SELECT, req, generate=model)
    assert out["mode"] == "hybrid" and out["results"]["check"]["result"] == "gap"
    assert out["results"]["check"]["evidence"][0]["first_missing"] == "persisted"
    body = model.call_args.args[0]
    assert "PRIVATE" not in body and "persisted" in body and "witnessed" in body
    assert "documented" in out["model_text"] and model.call_count == 1


def test_dynamic_escalation_for_inconclusive_check():
    selection = dict(
        version=4,
        steps=[dict(id="cause", record="obs", skill="hypothesis-driven-closed-loop")],
        unanswered=False,
    )
    req = dict(
        question="Which cause is supported?",
        records={
            "obs": {
                "predictions": {"disk": "fail", "network": "fail"},
                "observation": "fail",
            }
        },
    )
    out = run(selection, req)
    assert out["results"]["cause"]["result"] == "indistinguishable"
    assert out["mode"] == "hybrid" and out["reason"] == "uncertain_result"
    assert list(out["instructions"]) == ["hypothesis-driven-closed-loop"]


def test_conflict_and_model_failure_do_not_erase_evidence():
    steps = [
        dict(id=k, skill="why-is-that", record=k, claim="receipt")
        for k in ("one", "two")
    ]
    req = dict(
        question="Compare records",
        records=dict(
            one=dict(chain=["x"], witnessed=[]), two=dict(chain=["x"], witnessed=["x"])
        ),
    )
    out = run(
        dict(version=4, steps=steps, unanswered=False),
        req,
        generate=Mock(side_effect=TimeoutError),
        model="gpt-6.3-astra",
        calibration=CALIBRATION,
    )
    assert out["mode"] == "hybrid" and out["status"] == "conflict"
    assert out["text_error"] == "generation_failed"
    assert out["conflicts"] == {"receipt": {"one": "gap", "two": "documented"}}


def test_dependencies_keep_the_graph_and_preserve_unanswered():
    req = load_yaml((ROOT / "examples/v4/request.yaml").read_text())
    plan = load_yaml((ROOT / "examples/v4/plan.yaml").read_text())
    never = Mock(side_effect=AssertionError)
    out = run(plan, req, generate=never, model="gpt-6.2-sol", calibration=CALIBRATION)
    assert out["mode"] == "graph" and out["reason"] == "preserve_structure"
    assert out["results"]["provider"]["result"] == "unwired"
    out = run(
        dict(DIRECT, unanswered=True),
        model="gpt-6.3-astra",
        calibration=CALIBRATION,
        generate=never,
    )
    assert out["status"] == "partial" and out["unanswered"]
    never.assert_not_called()


def test_prior_is_explicit_and_profile_specific():
    for model, expected in [
        ("gpt-6-luna", "graph"),
        ("gpt-6.3-astra", "text"),
        ("unknown", "graph"),
    ]:
        generate = Mock(return_value="Missing evidence.")
        out = run(model=model, calibration=CALIBRATION, generate=generate)
        assert out["mode"] == expected
        assert generate.call_count == int(expected == "text")
        if expected == "text":
            assert "results" not in out and "persisted" in generate.call_args.args[0]
    assert run(model="gpt-6.3-astra")["mode"] == "graph"


def test_uncertain_costs_do_not_break_accuracy_tie():
    t = dict(items=5, correct=3, total_tokens=10)
    v = dict(items=5, correct=3, total_tokens=11)
    doc = {"core": {"x": {"arms": {"V": v, "T": t}}}}
    assert router.preference(doc, "x", 1)["preferred"] == "text"
    v["total_tokens"] = None
    assert router.preference(doc, "x", 1)["preferred"] == "graph"
    v["items"] = 4
    with pytest.raises(ValueError, match="unpaired"):
        router.preference(doc, "x", 1)


def test_no_retry_after_text_failure_and_graph_fallback():
    generate = Mock(side_effect=TimeoutError)
    out = run(model="gpt-6.3-astra", calibration=CALIBRATION, generate=generate)
    assert out["mode"] == "graph" and out["reason"] == "text_failed"
    assert out["results"]["check"]["result"] == "gap"
    generate.assert_called_once()
    partial = run(SELECT, generate=lambda _: "")
    assert (
        partial["status"] == "partial"
        and partial["results"]["check"]["result"] == "gap"
    )


@pytest.mark.parametrize(
    "bad",
    [
        dict(GUIDE, guides=["../../README"]),
        dict(GUIDE, guides=["why-is-that", "why-is-that"]),
        dict(GUIDE, explain=True),
        dict(GUIDE, guides=[]),
        dict(DIRECT, mode="text"),
        dict(DIRECT, steps=[dict(id="step", skill="playwright", record="invoice")]),
        dict(DIRECT, steps=[dict(id="step", skill="why-is-that", record="absent")]),
    ],
)
def test_bad_proposals_fail_closed(bad):
    with pytest.raises(ValueError):
        run(bad)


def test_model_cannot_modify_eligibility():
    def bypass(packet):
        packet["candidates"]["invoice"].append("playwright")
        return dict(
            DIRECT, steps=[dict(id="fake", skill="playwright", record="invoice")]
        )

    with pytest.raises(ValueError, match="ineligible"):
        router.select(REQUEST, bypass)


def test_cli_validated_and_model_selected_paths(monkeypatch, capsys):
    path = str(EXAMPLE / "request.yaml")
    args = ["adaptive", path]
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out)["candidates"]["invoice"] == [
        "why-is-that"
    ]
    assert main(args + ["--execute"]) == 2
    assert main(args + ["--plan", str(EXAMPLE / "selection.yaml"), "--execute"]) == 0
    assert json.loads(capsys.readouterr().out)["mode"] == "hybrid"
    model = Mock(side_effect=[json.dumps(SELECT), "Check persistence."])
    monkeypatch.setattr(compose_cli, "endpoint_client", lambda *a, **kw: model)
    assert (
        main(
            args
            + [
                "--endpoint",
                "http://example.invalid",
                "--model",
                "example",
                "--execute",
            ]
        )
        == 0
    )
    out = json.loads(capsys.readouterr().out)
    assert out["model_text"] == "Check persistence." and model.call_count == 2
    assert out["results"]["check"]["result"] == "gap"


def test_offline_preview_uses_only_the_chosen_profile(tmp_path, capsys):
    path = tmp_path / "direct.json"
    path.write_text(json.dumps(DIRECT))
    args = [
        "adaptive",
        str(EXAMPLE / "request.yaml"),
        "--plan",
        str(path),
        "--calibration",
        str(ROOT / "benchmarks/v4/results.json"),
        "--model",
        "gpt-6.3-astra",
    ]
    assert main(args) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["mode"] == "text" and data["status"] == "planned"
    assert main(args + ["--execute"]) == 1
    assert json.loads(capsys.readouterr().out)["status"] == "model_required"


@pytest.mark.parametrize("observation", [None, "missing"])
def test_empty_predictions_abstain_before_history(observation):
    req = dict(
        question="Explain the leading cause",
        records={"obs": {"predictions": {}, "observation": observation}},
    )
    selection = dict(
        version=4,
        steps=[dict(id="cause", record="obs", skill="hypothesis-driven-closed-loop")],
        unanswered=False,
        explain=True,
    )
    never = Mock(side_effect=AssertionError)
    result = run(
        dict(selection, explain=False),
        req,
        generate=never,
        model="gpt-6.3-astra",
        calibration=CALIBRATION,
    )
    assert result["mode"] == "abstain" and result["unanswered"]
    assert result["status"] == result["results"]["cause"]["status"] == "unsupported"
    assert result["results"]["cause"]["evidence"][0]["reason"] == "no_predictions"
    never.assert_not_called()

    explain = Mock(return_value="A hypothesis is confirmed.")
    out = run(selection, req, generate=explain)
    packet = json.loads(explain.call_args.args[0].split("\n", 1)[1])
    assert packet["unanswered"] and "records" not in packet
    assert out["results"] == result["results"]
    assert out["mode"] == "hybrid" and out["status"] == "unsupported"


def test_mixed_request_with_a_separate_guide():
    selection = dict(DIRECT, guides=["coordinate-agent-tests"])
    out = run(selection)
    assert out["mode"] == "hybrid" and out["reason"] == "procedure_and_check"
    assert set(out["instructions"]) == {"coordinate-agent-tests", "why-is-that"}
    assert out["results"]["check"]["result"] == "gap"


def test_published_smoke_integrity_and_offline_routes():
    from skillgraph.bench_v4 import usage
    from skillgraph.study import ledger

    directory = ROOT / "benchmarks/adaptive"
    calls = ledger(directory / "calls.jsonl")
    report = json.loads((directory / "smoke.json").read_text())
    assert report["usage"] == usage(calls.values())
    assert len(report["cases"]) == 5
    for case in report["cases"]:
        selection, *additional = [calls.pop(job) for job in case["jobs"]]
        selection = json.loads(json.loads(selection["raw_text"])["response"])
        local = run(selection, case["request"])
        assert local["mode"] == case["expected_mode"]
        for key in ("mode", "status", "reason", "results", "unanswered", "plan"):
            assert local.get(key) == case["outcome"].get(key)
        if additional:
            assert len(additional) == 1
            assert (
                json.loads(additional[0]["raw_text"])["response"].strip()
                == case["outcome"]["model_text"]
            )
    assert not calls
