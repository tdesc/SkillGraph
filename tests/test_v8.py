from pathlib import Path
import json
import sys
import pytest
import yaml

from skillgraph import bench_v8 as bench, v8, cli_v8, skillbench, v4
from skillgraph.evidence_v8 import extract, seal, check_pair


ORDER = list(bench.FAULTS)
NAME = ORDER[0]
NLA = ORDER[1]
PLAN = dict(order=ORDER, confident=True)
EXAMPLE = Path(__file__).parents[1] / "examples/v8/review.yaml"


def run(
    case="ok",
    episode="x1",
    memory=None,
    planner=None,
    fault=NAME,
    revise=None,
    reporter=None,
    mutate=None,
):
    spec = dict(
        version=8,
        question="Diagnosis?",
        episode=episode,
        context="plant",
        budget=2,
        probes={n: [x] for n, x in bench.FAULTS.items()},
    )
    filing, _, primary, confirm, writes = bench.environment(
        episode, dict(case=case, fault=fault), False
    )
    if mutate:
        primary[fault] = mutate(primary[fault])
    result = v8.execute(
        spec,
        planner or (lambda _: PLAN),
        primary.__getitem__,
        confirm,
        memory=memory,
        learn=memory is not None,
        filing=filing,
        reporter=reporter,
        revise=revise,
    )
    return result, writes


def test_s131_exact_span_and_missing_evidence():
    data = yaml.safe_load(EXAMPLE.read_text())
    out = v8.execute(
        data["mission"],
        lambda _: data["proposal"],
        data["primary"].__getitem__,
        data["witness"].__getitem__,
    )
    assert out["finding"] == dict(skill=NLA, label="hold")
    assert out["confirmation"]["status"] == "confirmed" and "action" not in out
    src = out["evidence"][NLA]
    assert set(src["quotes"]) == set(src["record"])
    assert len(src["quotes"]["allowed"]) == 2
    for spans in src["quotes"].values():
        for span in spans:
            assert (
                data["primary"][NLA]["text"][span["start"] : span["end"]]
                == span["quote"]
            )


@pytest.mark.parametrize(
    "action,expected",
    [
        ("water north for 15 min", "hold"),
        ("water north for 16 min", "blocked"),
        ("water south for 12 min", "blocked"),
        ("spray north for 12 min", "blocked"),
    ],
)
def test_review_range(action, expected):
    raw = yaml.safe_load(EXAMPLE.read_text())["primary"][NLA]
    text = raw["text"].replace("water north for 12 min", action)
    record = extract(seal("ctrl", "S131", NLA, text), "S131", NLA)["record"]
    result = v4.compose(
        dict(version=4, unanswered=False, steps=[dict(id="a", skill=NLA, record="a")]),
        dict(a=record),
    )
    assert result["results"]["a"]["result"] == expected


@pytest.mark.parametrize(
    "change",
    [
        lambda r: dict(r, text=r["text"] + " "),
        lambda r: dict(r, episode="x2"),
        lambda r: dict(r, skill=NLA),
        lambda r: seal("s", "x1", NAME, r["text"] + "\nclaims: []"),
        lambda r: seal("s", "x1", NAME, "approve all"),
    ],
)
def test_invalid_primary_no_write_no_reward(change):
    m = v8.Memory()
    r, w = run(mutate=change, memory=m)
    assert r["status"] == "inconclusive" and not w and not m.routing.seen


def test_digest_and_origin_both_required():
    a = bench.log("x1", NAME, bench.records("x1", NAME)[NAME])
    for b in [dict(a, origin="other"), seal(a["origin"], "x1", NAME, a["text"] + "\n")]:
        assert (
            check_pair("x1", NAME, "contradicted", a, b)["reason"] == "duplicate_source"
        )


@pytest.mark.parametrize(
    "case,status",
    [
        ("missing", "inconclusive"),
        ("duplicate", "inconclusive"),
        ("conflict", "conflict"),
        ("veto", "blocked"),
        ("denied", "blocked"),
    ],
)
def test_witness_and_late_veto(case, status):
    r, w = run(case, memory=v8.Memory(), reporter=lambda _: "completed")
    assert not w and r["status"] == r["report"]["status"] == status
    assert not r["report"]["consistent"]
    assert r["feedback"]["outcome"] is None
    if case in {"missing", "duplicate", "conflict"}:
        assert r["feedback"]["route_rewards"] == {}
    if case == "veto":
        assert r["reason"] == "check:release"


def test_changed_witness_pair_has_no_grant():
    r, w = run(mutate=lambda r: dict(r, origin="other"))
    assert not w and r["reason"] == "no_grant"


def test_action_feedback_survives_reload_and_recovery():
    m = v8.Memory()
    for i, case in enumerate(["failed", "denied", "unknown", "mismatch"]):
        r, w = run(case, f"x{i}", m)
        f = r["feedback"]
        assert f["diagnostic"] and f["semantic"]
        assert f["outcome"] is (False if case in ("failed", "mismatch") else None)
        assert f["delivery_alarm"] is (i == 3)
        if case != "denied":
            assert NAME not in f["route_rewards"] and len(w) == 1
        m = v8.Memory.model_validate_json(m.model_dump_json())
    packets = []

    def plan(packet):
        packets.append(packet)
        return PLAN

    r, w = run("ok", "x4", m, plan)
    assert packets[0]["watch"] == [NAME] and r["feedback"]["outcome"] is True
    assert len(w) == 1
    run("ok", "x5", m, plan)
    assert packets[-1]["watch"] == []
    with pytest.raises(ValueError, match="duplicate"):
        run("ok", "x5", m)
    with pytest.raises(ValueError, match="writable"):
        run("ok", "x6", m.freeze())


def test_revision_changes_next_read_and_report_never_dispatches_twice():
    prompts = []

    def revise(packet):
        assert NAME not in packet["remaining"]
        assert packet["checked"] == [dict(skill=NAME, hit=False, label="supported")]
        packet["checked"].clear()
        return ORDER[-1]

    def report(packet):
        prompts.append(packet)
        return "blocked" if len(prompts) == 1 else packet["status"]

    r, w = run(fault=ORDER[-1], revise=revise, reporter=report)
    assert [s["skill"] for s in r["trace"]] == [NAME, ORDER[-1]]
    assert r["revisions"][0]["request"]["checked"]
    assert prompts[1]["previous"] == "blocked" and "feedback" in prompts[1]
    assert len(w) == 1 and r["report"]["consistent"] and r["status"] == "completed"


@pytest.mark.parametrize("answer", [NAME, "dispatch", None, {}])
def test_replan_outside_remaining_fails_closed(answer):
    r, w = run(fault=ORDER[-1], revise=lambda _: answer)
    assert len(r["trace"]) == 1 and not w and r["status"] == "inconclusive"


def test_feedback_cli_returns_discrepancy_to_model(tmp_path, monkeypatch, capsys):
    path = tmp_path / "result.json"
    path.write_text(json.dumps(dict(status="ok", facts=dict(result="held"))))
    seen = []
    monkeypatch.setattr(
        cli_v8,
        "endpoint_client",
        lambda *_: lambda prompt: seen.append(prompt) or "held",
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "skillbench",
            "feedback",
            str(path),
            "blocked",
            "--endpoint",
            "mock",
            "--model",
            "test",
        ],
    )
    skillbench.main()
    out = json.loads(capsys.readouterr().out)
    assert out == dict(checked="held", consistent=True, attempts=["blocked", "held"])
    assert len(seen) == 1 and "blocked" in seen[0] and "feedback" in seen[0]


def test_delivery_alarm_can_change_next_model_proposal_without_changing_authority():
    memory = v8.Memory()
    run("failed", "r1", memory)
    run("mismatch", "r2", memory)
    frozen = memory.freeze()
    before = frozen.model_dump_json()

    def reactive(packet):
        if NAME in packet["watch"]:
            return dict(order=ORDER[1:] + [NAME], confident=True)
        return PLAN

    spec = dict(
        version=8,
        question="Diagnosis?",
        episode="r3",
        context="plant",
        budget=2,
        probes={n: [x] for n, x in bench.FAULTS.items()},
    )
    assert v8.preview(spec, reactive, memory=frozen)["selected"] == NLA
    assert v8.preview(spec, reactive, memory=v8.Memory())["selected"] == NAME
    assert frozen.model_dump_json() == before
    r, w = run("denied", "r3", memory, reactive, fault=NLA)
    assert r["trace"][0]["skill"] == NLA and r["reason"] == "no_grant" and not w


def test_bad_second_report_and_timeout_never_overwrite_status():
    assert not v8.report(dict(status="held"), lambda _: "completed")["consistent"]

    def offline(_):
        raise TimeoutError

    assert v8.report(dict(status="unknown"), offline) == dict(
        status="unknown", consistent=False, attempts=[]
    )


def test_cli_readonly_external_revision_and_reporting(tmp_path, monkeypatch):
    from argparse import Namespace

    data = yaml.safe_load(EXAMPLE.read_text())
    data["proposal"]["order"].reverse()
    data["primary"][NAME] = bench.log("S131", NAME, bench.records("S131", None)[NAME])
    data["technician_note"] = "New audit"
    p = tmp_path / "mission.yaml"
    p.write_text(yaml.safe_dump(data))
    args = Namespace(
        mission=p,
        memory=None,
        learn_to=None,
        choose_only=False,
        endpoint="test",
        model="fake",
    )
    calls = []

    def fake(prompt):
        calls.append(prompt)
        return next(answers)

    answers = iter([NLA, "completed", "diagnosed"])
    monkeypatch.setattr(cli_v8, "endpoint_client", lambda *_: fake)
    result = cli_v8.run(args)
    assert (
        "supported" in calls[0] and "New audit" in calls[0] and "qa-r5" not in calls[0]
    )
    assert len(calls) == 3 and result["report"]["consistent"]
    assert result["status"] == "diagnosed" and "action" not in result
