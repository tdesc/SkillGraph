import json
import sys
import pytest

from benchmarks.agents import run, score
from skillgraph import skillbench
from skillgraph.feedback import feedback


def test_installed_guide_is_injected_only_when_guided():
    guide = run.body(run.SKILL)[1]
    assert all(guide in run.reference(arm) for arm in "DE")
    assert all(guide not in run.reference(arm) for arm in "ABCS")
    assert all(name in guide for name in run.NAMES[1:])


def test_control_prompts_identical():
    items = [{"question": "What was applied?", "data": {"requested": "a"}}]
    assert run.prompt("A", items) == run.prompt("S", items)
    assert run.prompt("D", items, routing=True) == run.prompt("E", items, routing=True)


@pytest.mark.parametrize("raw", ["[]", '["ok","ok"]', '[""]', "bad", "null"])
def test_malformed_prediction_is_not_a_hit(raw):
    assert run.parse(raw, 1) == [None]


def test_tool_ids_are_strict_and_do_not_accept_booleans():
    assert run.parse('[true,-1,0,1,"2",5]', 6, True) == [
        None,
        None,
        "none",
        "ast-scanner",
        None,
        None,
    ]


def test_feedback_trigger_has_no_reference_labels():
    assert feedback("held", None) is None
    assert feedback(None, None)
    assert feedback("accepted", {"status": "ok", "facts": {"result": "blocked"}})
    assert not feedback("BLOCKED", {"status": "ok", "facts": {"result": "blocked"}})
    assert feedback("ok", {"status": "limit"})


def test_real_graph_and_one_feedback_pass():
    items = [
        dict(
            id="x",
            question="Find a definition",
            data=dict(name="work", source="def work(): pass"),
        ),
        dict(id="y", question="Was it called yesterday?", data={}),
    ]
    replies = iter(["[1,0]", '["clear","unknown"]', '["found","changed"]'])
    calls = []

    def call(stage, prompt):
        calls.append(stage)
        return next(replies)

    graphs = {"ast-scanner": run.compile_skill(run.BUILTINS / "ast-scanner")}
    rows = run.trial("E", items, call, graphs)
    assert calls == ["route", "answer", "feedback"]
    assert rows[0]["observation"]["facts"]["result"] == "found"
    assert rows[0]["answer"] == "found" and rows[0]["feedback"]
    assert rows[1]["answer"] == "unknown" and rows[1]["feedback"] is None


def test_feedback_cli_uses_result_not_status(tmp_path, monkeypatch, capsys):
    p = tmp_path / "observation.json"
    p.write_text(json.dumps({"status": "ok", "facts": {"result": "blocked"}}))
    monkeypatch.setattr(sys, "argv", ["skillbench", "feedback", str(p), "accepted"])
    skillbench.main()
    assert not json.loads(capsys.readouterr().out)["consistent"]


def test_sign_test_uses_whole_batches():
    result = score.compare([True] * 10, [False] * 10, 5)
    assert result["items"]["wins"] == 10
    assert result["batches"]["wins"] == 2
    assert result["p_batch"] == 0.5
    assert score.sign_test(0, 0) == 1


def test_primary_evidence_and_lock():
    from benchmarks.agents import audit

    path = score.HERE / "primary.jsonl"
    summary = score.score(path)
    assert audit.audit(path) == sum(a["calls"] for a in summary["arms"].values())


def test_each_supported_reference_matches_actual_graph():
    # Post-experiment audit only. Generation must never consult this file.
    items = json.loads((score.HERE / "tasks.json").read_text())
    key = json.loads((score.HERE / "key.json").read_text())
    graphs = {name: run.compile_skill(run.BUILTINS / name) for name in run.NAMES[1:]}
    for item in items:
        expected = key[item["id"]]
        if expected["route"] == "none":
            assert expected["answer"] == "unknown"
        else:
            observed = run.observe(graphs, expected["route"], item["data"])
            assert observed["facts"]["result"] == expected["answer"], item["id"]


def test_audit_rejects_tampered_prompt(tmp_path):
    from benchmarks.agents import audit

    content = (score.HERE / "primary.jsonl").read_text().splitlines()
    row = json.loads(content[0])
    row["calls"][0]["prompt_sha256"] = "altered"
    content[0] = json.dumps(row)
    path = tmp_path / "tampered.jsonl"
    path.write_text("\n".join(content))
    with pytest.raises(ValueError, match="prompts|hashes"):
        audit.audit(path)


def test_single_evidence_and_gateway_receipts():
    from benchmarks.agents import audit

    path = score.HERE / "single.jsonl"
    summary = score.score(path, single=True)
    assert audit.audit(path, single=True) == sum(
        a["calls"] for a in summary["arms"].values()
    )
    assert audit.gateway() == 36


def test_local_dashboard_contains_both_complete_tables():
    from benchmarks.agents import report

    html = report.render()
    assert html.count("<tr data-route=") == 60
    assert html.count("<meter ") == 12
    assert "<script src=" not in html
